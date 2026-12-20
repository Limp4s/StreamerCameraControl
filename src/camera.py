"""Single-owner native camera lifecycle; asynchronous latest-frame mailbox."""
from __future__ import annotations
import copy
from dataclasses import dataclass, field
from enum import Enum
import logging
import threading
import time
from .actions import ActionWorker, valid_bindings
from .gestures import GestureEngine
from .devices import camera_sources
from .models import Cancelled, ModelError
from .vision import MediaPipeProcessor, safe_close

log=logging.getLogger("scc")
class State(str,Enum):
    STOPPED="STOPPED";STARTING="STARTING";RUNNING="RUNNING"
    RECONFIGURING="RECONFIGURING";STOPPING="STOPPING";ERROR="ERROR"

class CameraError(RuntimeError):pass

@dataclass(frozen=True)
class Snapshot:
    state: State
    message: str
    message_args: dict
    virtual: str
    resolution: tuple|None
    fps: float
    frame: object
    frame_id: int
    detected: dict
    hands: int
    faces: int
    tracking: str
    action: tuple|None
    commands: str
    participants: dict = field(default_factory=dict)

class CameraSession:
    """Owns physical capture, processor and optional virtual capture."""
    def __init__(self,settings,cancelled,report):
        self.cap=None; self.processor=None; self.virtual=None; self.virtual_size=None
        self.virtual_status="virtual.off"; self.first_frame=None;self.report=report
        import cv2
        self.cv=cv2;cv2.setNumThreads(2)
        try:
            self.cap,self.first_frame=self._open_camera(settings,cancelled)
            self.processor=MediaPipeProcessor(cv2,settings,cancelled,report)
            if cancelled():raise Cancelled()
            w,h=self.first_frame.shape[1],self.first_frame.shape[0]
            self._open_virtual(settings,w,h)
        except BaseException:
            self.close()
            raise

    def _open_camera(self,s,cancelled):
        cv=self.cv
        w,h=map(int,s["camera_resolution"].split("x"))
        for backend, index in camera_sources(s["camera_id"]):
            if cancelled():raise Cancelled()
            cam=None
            try:
                cam=cv.VideoCapture(index,backend)
                if not cam.isOpened():continue
                if (backend, index) not in camera_sources(s["camera_id"]):
                    continue
                for prop,value in ((cv.CAP_PROP_FOURCC,cv.VideoWriter_fourcc(*"MJPG")),
                    (cv.CAP_PROP_FRAME_WIDTH,w),(cv.CAP_PROP_FRAME_HEIGHT,h),
                    (cv.CAP_PROP_FPS,s["camera_fps"]),(cv.CAP_PROP_BUFFERSIZE,1)):
                    try:cam.set(prop,value)
                    except Exception:log.debug("Camera rejected property %s",prop)
                for _ in range(5):
                    if cancelled():raise Cancelled()
                    ok,frame=cam.read()
                    if ok and frame is not None and frame.ndim==3 and frame.shape[2]==3 and frame.size:
                        result=cam;cam=None
                        return result,frame
                    time.sleep(.05)
            except Cancelled:raise
            except Exception:log.exception("Physical camera backend %s failed",backend)
            finally:safe_close(cam,"release")
        raise CameraError("physical capture unavailable")

    def _open_virtual(self,s,w,h):
        safe_close(self.virtual);self.virtual=None;self.virtual_size=None
        if not s["virtual_camera_enabled"]:
            self.virtual_status="virtual.off";return
        try:
            import pyvirtualcam
            self.virtual=pyvirtualcam.Camera(width=w,height=h,fps=s["camera_fps"],
                fmt=pyvirtualcam.PixelFormat.RGB,device="Streamer Camera Control",backend="unitycapture")
            self.virtual_size=(w,h)
            self.virtual_status="virtual.ready"
        except Exception:
            log.exception("Virtual camera unavailable")
            self.virtual_status="virtual.error"
            self.report("virtual.error",{})

    def read(self,s,render):
        if self.first_frame is not None:
            frame,self.first_frame=self.first_frame,None
            ok=True
        else:
            try:ok,frame=self.cap.read()
            except Exception:
                log.exception("Camera read failed")
                return None
        if not ok or frame is None or frame.ndim!=3 or frame.shape[2]!=3 or not frame.size:
            return None
        w,h=frame.shape[1],frame.shape[0]
        if self.virtual is not None and self.virtual_size!=(w,h):
            self._open_virtual(s,w,h)
        analysis=self.processor.process(frame,s,render=render or self.virtual is not None)
        if self.virtual is not None and analysis.rgb is not None:
            try:self.virtual.send(analysis.rgb)
            except Exception:
                log.exception("Virtual camera send failed")
                safe_close(self.virtual); self.virtual=None;self.virtual_size=None
                self.virtual_status="virtual.error";self.report("virtual.error",{})
        return analysis,(w,h),self.virtual_status

    def interrupt(self):
        if self.processor is not None:self.processor.reset_temporal()

    def close(self):
        cap,self.cap=self.cap,None
        virtual,self.virtual=self.virtual,None
        processor,self.processor=self.processor,None
        self.first_frame=None
        safe_close(virtual);safe_close(cap,"release");safe_close(processor)

CAMERA_KEYS=("camera_id","camera_resolution","camera_fps","virtual_camera_enabled","face_tracking_enabled","face_presence_gate","swap_hand_sides")
COMMAND_KEYS=("bindings","scripts","cooldown_seconds")

class CameraController:
    def __init__(self,settings,session_factory=CameraSession,action_executor=None,clock=time.monotonic):
        self._cv=threading.Condition(threading.RLock())
        self._settings=copy.deepcopy(settings)
        self._desired=False;self._closing=False;self._preview=True
        self._generation=0;self._command_epoch=0
        self._state=State.STOPPED;self._message="camera.off";self._message_args={}
        self._virtual="virtual.off";self._resolution=None;self._fps=0.
        self._frame=None;self._frame_id=0;self._detected={};self._participants={};self._hands=0;self._faces=0
        self._tracking="recognition.wait";self._commands="recognition.paused";self._action=None
        self._factory=session_factory;self._clock=clock
        args={} if action_executor is None else {"executor":action_executor}
        self.actions=ActionWorker(self._report,**args)
        self.thread=threading.Thread(target=self._run,name="SCC-Camera",daemon=True)
        self.thread.start()

    def _report(self,key,args):
        detail=args.get("detail")
        if detail:log.warning("%s: %s",key,detail)
        with self._cv:
            self._action=(key,dict(args))
            self._cv.notify_all()

    def _clear_frame(self):
        self._frame=None;self._frame_id+=1;self._detected={};self._participants={};self._hands=0;self._faces=0
        self._tracking="recognition.wait";self._commands="recognition.paused";self._fps=0.

    def _state_set(self,state,message,args=None):
        self._state=state;self._message=message;self._message_args=args or {}
        self._cv.notify_all()

    def start(self):
        with self._cv:
            if self._closing or self._desired or self._state==State.STOPPING:return False
            if not self.thread.is_alive():
                self.thread=threading.Thread(target=self._run,name="SCC-Camera",daemon=True)
                self.thread.start()
            self._desired=True;self._generation+=1;self._command_epoch+=1
            self._clear_frame();self._action=None;self._resolution=None;self._virtual="virtual.waiting"
            self.actions.cancel();self._state_set(State.STARTING,"camera.loading")
            return True

    def update(self,settings,preview=True):
        with self._cv:
            camera_changed=any(self._settings[k]!=settings[k] for k in CAMERA_KEYS)
            command_changed=any(self._settings[k]!=settings[k] for k in COMMAND_KEYS)
            self._settings=copy.deepcopy(settings);self._preview=preview
            if camera_changed and self._desired:
                self._generation+=1;self._command_epoch+=1
                self.actions.cancel();self._clear_frame();self._resolution=None;self._virtual="virtual.waiting"
                self._state_set(State.RECONFIGURING,"camera.reconfiguring")
            elif command_changed:
                self._command_epoch+=1;self.actions.cancel()
                self._commands="recognition.paused"
            if not preview and self._frame is not None:
                self._frame=None;self._frame_id+=1
            self._cv.notify_all()

    def stop(self):
        with self._cv:
            self._desired=False;self._generation+=1;self._command_epoch+=1
            self.actions.cancel();self._clear_frame();self._resolution=None;self._virtual="virtual.off"
            if self._state!=State.STOPPED:self._state_set(State.STOPPING,"camera.stopping")
            self._cv.notify_all()

    def close(self):
        with self._cv:
            self._closing=True
            self.stop()
            self.actions.close()
            self._cv.notify_all()

    def is_closed(self):
        return not self.thread.is_alive() and not self.actions.thread.is_alive()

    def manual_script(self,target):
        with self._cv:
            return self.actions.submit("manual",{"action":"script","target":target},self._settings["scripts"])

    def snapshot(self):
        with self._cv:
            return Snapshot(self._state,self._message,dict(self._message_args),self._virtual,self._resolution,self._fps,
                self._frame,self._frame_id,dict(self._detected),self._hands,self._faces,self._tracking,
                copy.deepcopy(self._action),self._commands,copy.deepcopy(self._participants))

    def _cancelled(self,generation):
        with self._cv:return self._closing or not self._desired or generation!=self._generation

    def _wait(self,seconds):
        with self._cv:self._cv.wait(timeout=seconds)

    def _run(self):
        session=None;generation=-1;command_epoch=-1;attempt=0;failures=0;fps_times=[]
        engine=GestureEngine(clock=self._clock);previous_allowed=False;bindings={}
        try:
            while True:
                with self._cv:
                    desired=self._desired;closing=self._closing
                    wanted=self._generation;settings=self._settings
                    preview=self._preview
                    epoch=self._command_epoch
                if session is not None and (not desired or generation!=wanted):
                    safe_close(session);session=None;engine.reset();self.actions.cancel()
                    failures=0;attempt=0;fps_times=[]
                if not desired:
                    with self._cv:
                        # Recheck desired after slow cleanup so a newer request isn't overwritten.
                        if not self._desired:
                            if self._state!=State.ERROR:self._state_set(State.STOPPED,"camera.off")
                            if self._closing:break
                            self._cv.wait()
                    continue
                if session is None:
                    if generation!=wanted:
                        attempt=0;failures=0;fps_times=[];engine.reset()
                    generation=wanted
                    try:
                        def report(key,args,gen=generation):
                            if not self._cancelled(gen):self._report(key,args)
                        session=self._factory(settings,lambda gen=generation:self._cancelled(gen),report)
                        if self._cancelled(generation):
                            safe_close(session);session=None;continue
                    except Cancelled:
                        continue
                    except Exception as e:
                        log.exception("Camera session initialization failed")
                        with self._cv:
                            if self._cancelled(generation):continue
                            retry=bool(attempt and attempt<5)
                            if retry:
                                attempt+=1
                                self._state_set(State.RECONFIGURING,"camera.reconnecting",{"attempt":attempt,"max":5})
                            else:
                                self._desired=False;self._clear_frame();self._virtual="virtual.off";self._resolution=None
                                self._state_set(State.ERROR,"error.model" if isinstance(e,ModelError) else "error.camera")
                        if retry:self._wait(min(2,attempt*.25))
                        continue
                    engine.reset();command_epoch=epoch;previous_allowed=False
                    bindings=valid_bindings(settings["bindings"],settings["scripts"])
                    with self._cv:
                        if not self._cancelled(generation):self._state_set(State.RUNNING,"camera.running")
                if self._cancelled(generation):continue
                if epoch!=command_epoch:
                    engine.reset();command_epoch=epoch;previous_allowed=False
                    bindings=valid_bindings(settings["bindings"],settings["scripts"])
                start=self._clock()
                try:result=session.read(settings,preview)
                except Exception:
                    log.exception("Frame processing failed")
                    safe_close(session);session=None;engine.reset();self.actions.cancel()
                    with self._cv:
                        if self._cancelled(generation):continue
                        self._desired=False;self._clear_frame();self._virtual="virtual.off";self._resolution=None
                        self._state_set(State.ERROR,"error.processing")
                    continue
                if self._cancelled(generation):continue
                if result is None:
                    engine.interrupt();self.actions.cancel()
                    try:session.interrupt()
                    except Exception:log.exception("Camera temporal reset failed")
                    failures+=1
                    with self._cv:
                        if self._cancelled(generation):continue
                        self._clear_frame();self._message="camera.no_frame";self._message_args={}
                    if failures>=3:
                        safe_close(session);session=None;failures=0;attempt+=1
                        with self._cv:
                            if self._cancelled(generation):continue
                            if attempt>5:
                                self._desired=False;self._virtual="virtual.off";self._resolution=None
                                self._state_set(State.ERROR,"error.camera")
                            else:
                                self._resolution=None;self._virtual="virtual.waiting"
                                self._state_set(State.RECONFIGURING,"camera.reconnecting",{"attempt":attempt,"max":5})
                        if attempt<=5:self._wait(min(2,attempt*.25))
                    else:self._wait(.05)
                    continue
                analysis,size,virtual=result
                failures=0;attempt=0
                end=self._clock()
                fps_times.append(end)
                fps_times=[t for t in fps_times if end-t<=2]
                measured=(len(fps_times)-1)/(fps_times[-1]-fps_times[0]) if len(fps_times)>1 and fps_times[-1]>fps_times[0] else 0.
                gated=settings["face_presence_gate"] and not analysis.face_present
                allowed=not gated
                with self._cv:
                    # Make the action submission and revision check atomic relative to update/stop.
                    if self._cancelled(generation):continue
                    if epoch!=self._command_epoch:
                        engine.reset();continue
                    if previous_allowed and not allowed:self.actions.cancel()
                    previous_allowed=allowed
                    if self._resolution is not None and self._resolution!=size:
                        engine.reset();self.actions.cancel()
                    events=engine.update(analysis.detected,bindings,settings["cooldown_seconds"],
                                         enabled=allowed,present=analysis.hand_count>0,now=end,
                                         group=analysis.group,tracking_gap=analysis.tracking_gap)
                    for key,binding in events:
                        if not self.actions.submit(key,binding,settings["scripts"]):self._report("error.queue",{})
                    self._resolution=size;self._fps=measured; self._virtual=virtual
                    self._message="camera.running";self._message_args={}
                    self._participants=analysis.participants
                    self._detected=analysis.detected;self._hands=analysis.hand_count;self._faces=analysis.face_count
                    self._tracking=("recognition.face_error" if (settings["face_presence_gate"] or settings["face_tracking_enabled"]) and not analysis.face_available else
                                    "recognition.face_gate" if gated else "recognition.found" if analysis.hand_count else "recognition.wait")
                    waiting=len(analysis.group)>1 and (analysis.tracking_gap or (analysis.hand_count and not analysis.detected))
                    self._commands="recognition.sync" if waiting else "recognition.paused" if not allowed else "recognition.ready" if engine.armed else "recognition.neutral"
                    if preview and self._preview and analysis.rgb is not None:
                        self._frame=analysis.rgb;self._frame_id+=1
                remaining=1/settings["camera_fps"]-(self._clock()-start)
                if remaining>0:self._wait(remaining)
        except Exception:
            log.critical("Camera worker crashed",exc_info=True)
            with self._cv:
                self._desired=False;self._clear_frame();self._state_set(State.ERROR,"error.processing")
        finally:
            safe_close(session);self.actions.cancel()
            with self._cv:
                if self._closing:self._state_set(State.STOPPED,"camera.off")
