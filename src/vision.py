"""MediaPipe inference and rendering. Native objects never leave the camera worker."""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field, replace
from functools import lru_cache
import logging
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .gestures import make_hand
from .tracking import ParticipantTracker, MAX_PARTICIPANTS, pose_points, consensus
from .localization import tr
from .models import verified_model
from .paths import FONT

log=logging.getLogger("scc")
LINKS=((0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),
       (9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17))

# BGR in the camera buffer. Labels are converted to RGB after mirroring.
WHITE = (255, 255, 255)
PERSON_COLORS = (WHITE, (255, 184, 70), (95, 220, 110), (60, 170, 255),
                 (235, 135, 225), (40, 235, 250), (225, 100, 145),
                 (170, 235, 55), (85, 100, 255))


def participant_color(uid):
    """Use the stable participant number for the face, both hands and cached overlays."""
    if uid is None:
        # An ambiguous wrist must not be presented as belonging to a known person.
        return (160, 160, 160)
    if uid == 0:
        return WHITE  # Hands-only mode without a face or pose.
    return PERSON_COLORS[(uid - 1) % len(PERSON_COLORS)]


@dataclass
class Analysis:
    rgb: np.ndarray | None
    detected: dict
    hand_count: int
    face_count: int
    face_present: bool
    face_available: bool
    participants: dict = field(default_factory=dict)
    group: tuple = ()
    tracking_gap: bool = False

def safe_close(obj, method="close"):
    if obj is not None:
        try:getattr(obj,method)()
        except Exception:log.exception("Resource cleanup failed: %s",method)

@lru_cache(maxsize=32)
def color_lut(gamma, contrast, brightness):
    vals=np.arange(256,dtype=np.float32)/255
    return np.clip(np.power(vals,1/max(gamma,.1))*255*contrast+brightness,0,255).astype(np.uint8)

@lru_cache(maxsize=32)
def font(size):
    return ImageFont.truetype(str(FONT),size)

@lru_cache(maxsize=512)
def label_patch(text,size,color):
    f=font(size)
    x0,y0,x1,y1=f.getbbox(text)
    image=Image.new("RGB",(max(1,x1-x0+12),max(1,y1-y0+10)),(25,28,32))
    ImageDraw.Draw(image).text((6-x0,5-y0),text,font=f,fill=color)
    patch=np.asarray(image)
    patch.setflags(write=False)
    return patch

def draw_label(rgb,text,x,y,size,color):
    patch=label_patch(text,size,color)
    h,w=rgb.shape[:2]
    ph,pw=patch.shape[:2]
    x=max(0,min(int(x),w-pw)); y=max(0,min(int(y),h-ph))
    ph=min(ph,h-y);pw=min(pw,w-x)
    if ph>0 and pw>0:
        rgb[y:y+ph,x:x+pw]=patch[:ph,:pw]

class MediaPipeProcessor:
    def __init__(self,cv2,settings,cancelled,report):
        self.cv=cv2
        self.report=report
        self.tracker=None; self.face=None
        self.pose=None
        self.people=ParticipantTracker()
        self.face_history=deque(maxlen=3)
        self.overlay_cache={}
        self.last_timestamp=-1
        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            self.mp=mp;self.vision=vision;self.options=python
            hand_data=verified_model("hand_landmarker.task",cancelled=cancelled)
            self.tracker=vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_buffer=hand_data),
                running_mode=vision.RunningMode.VIDEO,num_hands=2*MAX_PARTICIPANTS,
                min_hand_detection_confidence=.42,min_hand_presence_confidence=.42,min_tracking_confidence=.42))
            pose_data=verified_model("pose_landmarker_lite.task",cancelled=cancelled)
            self.pose=vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_buffer=pose_data),
                running_mode=vision.RunningMode.VIDEO,num_poses=MAX_PARTICIPANTS,
                min_pose_detection_confidence=.42,min_pose_presence_confidence=.42))
            # Face boxes can be hidden without turning off participant detection.
            try:
                face_data=verified_model("face_detector.tflite",cancelled=cancelled)
                self.face=vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
                    base_options=python.BaseOptions(model_asset_buffer=face_data),
                    running_mode=vision.RunningMode.VIDEO,min_detection_confidence=.55))
            except Exception:
                if cancelled():raise
                log.exception("Face detector initialization failed")
                report("recognition.face_error",{})
        except BaseException:
            self.close()
            raise

    def reset_temporal(self):
        # A dropped video frame invalidates gesture evidence, not the identity grace period.
        self.people.solo.reset()
        for track in self.people.tracks.values():
            track.resolver.reset()
            track.wrists.clear()
        self.face_history.clear()
        self.overlay_cache.clear()

    def close(self):
        tracker,self.tracker=self.tracker,None
        face,self.face=self.face,None
        pose,self.pose=self.pose,None
        safe_close(tracker);safe_close(face);safe_close(pose)
        self.reset_temporal()
        self.people.tracks.clear()

    def _faces(self,image,timestamp, infer_w,infer_h,fw,fh):
        if self.face is None:return []
        try:
            result=self.face.detect_for_video(image,timestamp)
        except Exception:
            log.exception("Face detector failed; disabling face detector for this session")
            safe_close(self.face);self.face=None
            self.face_history.clear()
            self.report("recognition.face_error",{})
            return []
        boxes=[]
        for detection in result.detections:
            bb=detection.bounding_box
            score=detection.categories[0].score if detection.categories else 0
            if score<.65 or min(bb.width,bb.height)<18*infer_w/384 or not .58<=bb.width/max(1,bb.height)<=1.65:
                continue
            sx,sy=fw/infer_w,fh/infer_h
            box=(max(0,int(bb.origin_x*sx)),max(0,int(bb.origin_y*sy)),
                 min(fw-1,int((bb.origin_x+bb.width)*sx)),min(fh-1,int((bb.origin_y+bb.height)*sy)))
            if box[2]>box[0] and box[3]>box[1]:boxes.append(box)
        return boxes

    def process(self,frame,settings,render=True):
        cv=self.cv;fh,fw=frame.shape[:2]
        if settings["night_vision"]:
            frame=cv.LUT(frame,color_lut(settings["gamma"],settings["contrast"],settings["brightness"]))
        quality=settings["image_quality"]
        if quality:
            blur=cv.GaussianBlur(frame,(0,0),1)
            strength=quality/100*1.5
            frame=cv.addWeighted(frame,1+strength,blur,-strength,0)
        iw=min(fw,settings["inference_width"]); ih=max(1,round(fh*iw/fw))
        small=cv.resize(frame,(iw,ih),interpolation=cv.INTER_AREA) if iw!=fw else frame
        rgb_small=cv.cvtColor(small,cv.COLOR_BGR2RGB)
        timestamp=max(int(time.monotonic()*1000),self.last_timestamp+1);self.last_timestamp=timestamp
        image=self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=rgb_small)
        detected_hands=self.tracker.detect_for_video(image,timestamp)
        boxes=self._faces(image,timestamp,iw,ih,fw,fh)
        pose_result=self.pose.detect_for_video(image,timestamp)
        poses=[pose_points(p,fw,fh) for p in pose_result.pose_landmarks]
        faces,anchors=self.people.update(boxes,[p for p in poses if p is not None],timestamp)
        if self.face is not None:
            self.face_history.append(bool(faces))
        face_present=self.face is not None and bool(faces) and sum(self.face_history)>=2
        hands=[]
        for idx,points in enumerate(detected_hands.hand_landmarks or []):
            categories=detected_hands.handedness[idx] if idx<len(detected_hands.handedness or []) else []
            hand=make_hand(points,categories,fw/fh)
            if hand is not None and settings.get("swap_hand_sides",False):
                scores={"RIGHT" if side=="LEFT" else "LEFT":value for side,value in hand.scores.items()}
                hand=replace(hand,scores=scores)
            hands.append(hand)
        display,participants,uncertain=self.people.hands(hands,anchors,fw,fh,timestamp)
        tracks=self.people.tracks
        group=tuple(sorted(t.generation for t in tracks.values()))
        missing = len(tracks) != len(anchors)
        if len(tracks)>1 and settings["face_presence_gate"] and len(faces)!=len(tracks):
            missing=True
        if len(tracks)>1:
            detected=consensus(participants,uncertain or missing or len(tracks)>MAX_PARTICIPANTS)
        else:
            detected=next(iter(participants.values()),{})
            if len(hands)>2 or missing:
                detected={}
        result=Analysis(None,detected,len(hands),len(faces),face_present,self.face is not None,
                        participants,group,missing)
        if not render:
            return result
        # Cached skeletons never contribute to command consensus.
        current=set()
        for uid,hand in display:
            if uid is not None and hand.side!="UNKNOWN":
                generation=tracks[uid].generation if uid else 0
                key=(uid,generation,hand.side)
                current.add(key)
                self.overlay_cache[key]=(timestamp,hand)
        for key,(at,hand) in list(self.overlay_cache.items()):
            uid,generation,_=key
            if (timestamp-at>1000*settings["hand_overlay_hold_seconds"] or
                    (uid and (uid not in tracks or tracks[uid].generation!=generation)) or
                    (not uid and tracks)):
                self.overlay_cache.pop(key)
            elif key not in current and (uid in anchors or not uid):
                display.append((uid,hand))
        # Camera buffers are owned by this worker. In-place drawing happens only after inference.
        label_positions=[]
        if settings["face_tracking_enabled"]:
            for index in anchors:
                x1,y1,x2,y2=map(round,tracks[index].box)
                color = participant_color(index)
                cv.rectangle(frame, (x1, y1), (x2, y2), color, 3, cv.LINE_AA)
                label_positions.append(("overlay.face",{"index":index},x1,x2,y1,color[::-1]))
        if settings["hand_overlay_enabled"]:
            for uid, hand in display:
                line_color = participant_color(uid)
                pts=[(round(x*fw),round(y*fh)) for x,y,_ in hand.points]
                for a,b in LINKS:cv.line(frame,pts[a],pts[b],line_color,2,cv.LINE_AA)
                for j,point in enumerate(pts):
                    cv.circle(frame,point,8 if j==0 else 5 if j in (4,8,12,16,20) else 3,line_color,-1,cv.LINE_AA)
                x,y=pts[0]
                label_positions.append(("hand."+hand.side,{"uid":uid,"gesture":hand.gesture},x,x,y,line_color[::-1]))
        if settings["mirror_camera"]:frame=cv.flip(frame,1)
        rgb=cv.cvtColor(frame,cv.COLOR_BGR2RGB)
        rgb=np.ascontiguousarray(rgb,dtype=np.uint8)
        size=max(16,min(32,round(fw/55)))
        for key,args,left,right,y,color in label_positions:
            x=fw-1-right if settings["mirror_camera"] else left
            lang=settings["language"]
            if key=="overlay.face":
                text=tr(lang,key,**args)
                ph,pw=label_patch(text,size,color).shape[:2]
                x+=(right-left-pw)//2
            else:
                text=tr(lang,key)
                if len(tracks)>1 and args["uid"]:
                    text=f'{args["uid"]} · {text} · {tr(lang,"gesture."+args["gesture"])}'
                ph=label_patch(text,size,color).shape[0]
            draw_label(rgb,text,x,y-ph-5,size,color)
        result.rgb=rgb
        return result
