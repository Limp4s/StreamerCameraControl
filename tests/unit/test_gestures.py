import itertools
import unittest
from src.gestures import classify_mask,detect_gesture,make_hand,HandResolver,Hand,GestureEngine
from src.config import GESTURES
from src.actions import valid_bindings

def binding(target="a", action="key",hold=.1):
    return {"target":target,"action":action,"hold_seconds":hold}

def landmarks(extended,thumb=False,scale=1,offset=(0,0),aspect=1.):
    points=[(0.,0.,0.) for _ in range(21)]
    points[5]=(.1,.12,0);points[9]=(0,.18,0);points[17]=(-.1,.12,0)
    for i,(tip,pip) in enumerate(((8,6),(12,10),(16,14),(20,18))):
        x=(i-1.5)*.045
        points[pip]=(x,.20,0)
        points[tip]=(x,.34 if i in extended else .14,0)
    points[3]=(.12,.12,0)
    points[4]=(.32 if thumb else .125,.12,0)
    return [(x*scale+offset[0],y*scale*aspect+offset[1],z*scale) for x,y,z in points]

class GestureTests(unittest.TestCase):
    def test_all_32_masks(self):
        found=set()
        for finger_mask in itertools.product((False,True),repeat=4):
            for thumb in (False,True):
                gesture=classify_mask(thumb,finger_mask);found.add(gesture)
                self.assertEqual(detect_gesture(landmarks([i for i,f in enumerate(finger_mask) if f],thumb)),gesture)
        self.assertEqual(found,set(GESTURES))
    def test_four_separate(self):
        self.assertEqual(detect_gesture(landmarks(range(4))),"FOUR")
        self.assertEqual(detect_gesture(landmarks(range(4),True)),"OPEN_PALM")
    def test_scale_aspect_and_translation(self):
        for scale,aspect in itertools.product((.08,.2,1.,2.,4.),(.75,1,1.77)):
            for thumb in (False,True):
                self.assertEqual(detect_gesture(landmarks([],thumb,scale,(.3,.4),aspect),aspect),"THUMB_UP" if thumb else "FIST")
    def test_invalid_points(self):
        self.assertEqual(detect_gesture([]),"UNKNOWN")
        self.assertEqual(detect_gesture([(0.,0.,0.)]*21),"UNKNOWN")
    def test_duplicate_overlap(self):
        r=HandResolver()
        one=Hand((),{"LEFT":.93,"RIGHT":.07},"ONE",(.2,.3),.2)
        two=Hand((),{"LEFT":.92,"RIGHT":.08},"FIST",(.201,.301),.2)
        result=list(r.resolve([one,two]));self.assertEqual(len(result),1);self.assertEqual(result[0].gesture,"ONE")
    def test_duplicate_side_nonoverlap(self):
        r=HandResolver()
        one=Hand((),{"LEFT":.93,"RIGHT":.07},"ONE",(.2,.3),.2)
        two=Hand((),{"LEFT":.92,"RIGHT":.08},"FIST",(.8,.3),.2)
        result=list(r.resolve([one,two]));self.assertEqual([x.side for x in result],["LEFT","UNKNOWN"])
    def test_identity_history_resolves_conflict(self):
        r=HandResolver()
        a=Hand((),{"LEFT":.94,"RIGHT":.06},"ONE",(.2,.3),.2)
        b=Hand((),{"LEFT":.06,"RIGHT":.94},"FIST",(.8,.3),.2)
        self.assertEqual({x.side for x in r.resolve([a,b])},{"LEFT","RIGHT"})
        mis=Hand((),{"LEFT":.7,"RIGHT":.3},"FIST",(.81,.3),.2)
        self.assertEqual({x.side for x in r.resolve([a,mis])},{"LEFT","RIGHT"})

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.engine=GestureEngine(max_gap=.25)
        self.b={"LEFT:FIST":binding("a"),"RIGHT:FIST":binding("b")}
    def step(self,det,t,**kwargs):return self.engine.update(det,self.b,.4,now=t,**kwargs)
    def test_all_sides_all_gestures(self):
        for gesture in GESTURES:
            for side in ("LEFT","RIGHT","BOTH"):
                with self.subTest(gesture=gesture,side=side):
                    e=GestureEngine()
                    bind={f"{side}:{gesture}":binding()}
                    d={side:gesture} if side!="BOTH" else {"LEFT":gesture,"RIGHT":gesture}
                    e.update({},bind,0.,now=0)
                    self.assertFalse(e.update(d,bind,0.,now=.01))
                    self.assertEqual(e.update(d,bind,0.,now=.12)[0][0],f"{side}:{gesture}")
    def test_requires_neutral_before_activation(self):
        d={"LEFT":"FIST"}
        self.assertFalse(self.step(d,0));self.assertFalse(self.step(d,.2))
        self.step({},.21);self.step(d,.22);self.assertEqual(len(self.step(d,.34)),1)
    def test_hold_once_and_cooldown(self):
        d={"LEFT":"FIST"};self.step({},0);self.step(d,.01)
        self.assertFalse(self.step(d,.05));self.assertEqual(len(self.step(d,.12)),1)
        self.assertFalse(self.step(d,.2))
        self.step({},.21);self.step(d,.22);self.assertFalse(self.step(d,.34))
        self.assertEqual(len(self.step(d,.53)),1)
    def test_gap_requires_new_neutral(self):
        d={"LEFT":"FIST"};self.step({},0);self.step(d,.01)
        self.assertFalse(self.step(d,8));self.assertFalse(self.step(d,8.2))
        self.step({},8.21);self.step(d,8.22);self.assertEqual(len(self.step(d,8.34)),1)
    def test_explicit_interrupt(self):
        self.step({},0);self.step({"LEFT":"FIST"},.01);self.engine.interrupt()
        self.assertFalse(self.step({"LEFT":"FIST"},.15));self.assertFalse(self.engine.armed)
    def test_reset_clears_cooldown(self):
        self.step({},0.);self.step({"LEFT":"FIST"},.01);self.step({"LEFT":"FIST"},.12)
        self.engine.reset()
        self.assertEqual(self.engine.last_actions,{});self.assertEqual(self.engine.fired,set());self.assertEqual(self.engine.since,{})
    def test_invalid_both_allows_individual(self):
        for empty in (binding(""),binding("a","none"),binding("not_a_key")):
            self.engine.reset();self.b["BOTH:FIST"]=empty;self.b=valid_bindings(self.b,[])
            d={"LEFT":"FIST","RIGHT":"FIST"};self.step({},0);self.step(d,.01)
            self.assertEqual({k for k,_ in self.step(d,.13)},{"LEFT:FIST","RIGHT:FIST"})
    def test_valid_both_priority(self):
        self.b["BOTH:FIST"]=binding("c");d={"LEFT":"FIST","RIGHT":"FIST"}
        self.step({},0);self.step(d,.01);self.assertEqual([k for k,_ in self.step(d,.12)],["BOTH:FIST"])
    def test_gate_off_resets_and_rearms(self):
        d={"LEFT":"FIST"};self.step({},0);self.step(d,.01)
        self.step(d,.08,enabled=False);self.assertFalse(self.step(d,.19))
        self.step({},.20,present=False);self.step(d,.21);self.assertTrue(self.step(d,.34))
    def test_unknown_hand_not_neutral(self):
        self.step({},0,present=True);self.assertFalse(self.engine.armed)


class ParticipantTests(unittest.TestCase):
    def setUp(self):
        from src.tracking import ParticipantTracker
        self.people=ParticipantTracker()
        self.a=(100,100,200,200)
        self.b=(700,100,800,200)

    def test_stable_numbers_drops_and_reuse(self):
        for frame in range(50):
            boxes=[self.a,self.b]
            if frame%2:boxes.reverse()
            faces,_=self.people.update(boxes,[],frame*40)
            self.assertEqual(faces,{1:self.a,2:self.b})
        self.assertEqual(self.people.update([self.b],[],2010)[0],{2:self.b})
        self.assertEqual(self.people.update([self.a,self.b],[],2210)[0],{1:self.a,2:self.b})
        self.assertEqual(self.people.update([self.b],[],2650)[0],{2:self.b})
        self.assertEqual(self.people.update([self.b],[],3080)[0],{2:self.b})
        self.assertEqual(self.people.update([self.b,self.a],[],3120)[0],{1:self.a,2:self.b})
        self.people.update([],[],3500)
        self.assertEqual(self.people.update([self.b],[],4100)[0],{1:self.b})

    def test_predictive_crossing(self):
        for i in range(9):
            x1=100+i*45
            x2=475-i*45
            one=(x1,120,x1+100,220)
            two=(x2,100,x2+100,200)
            result,_=self.people.update([two,one],[],100*i)
            self.assertEqual(result,{1:one,2:two})

    def test_two_independent_pairs_including_crossed_wrists(self):
        def hand(side,x):
            return make_hand(landmarks(range(4),True,.36,(x,.45)),
                              [type("Label",(),{"category_name":side,"score":.99})()])
        poses=[((150,150),[(90,270),(610,270)],210),
               ((750,150),[(390,270),(810,270)],210)]
        _,anchors=self.people.update([self.b,self.a],poses,0)
        raw=[hand("LEFT",.09),hand("RIGHT",.61),hand("LEFT",.39),hand("RIGHT",.81)]
        display,people,uncertain=self.people.hands(raw,anchors,1000,600,0)
        self.assertFalse(uncertain)
        self.assertEqual(len(display),4)
        self.assertEqual({(uid,h.side):h.points[0][0] for uid,h in display},
                         {(1,"LEFT"):.09,(1,"RIGHT"):.61,(2,"LEFT"):.39,(2,"RIGHT"):.81})
        self.assertEqual(people,{1:{"LEFT":"OPEN_PALM","RIGHT":"OPEN_PALM"},
                                 2:{"LEFT":"OPEN_PALM","RIGHT":"OPEN_PALM"}})
        self.assertIsNone(self.people.owner(hand("LEFT",.5),{1:[(489,270)],2:[(512,270)]},1000,600,60))

    def test_group_consensus_and_one_shot(self):
        from src.tracking import consensus
        palm={"RIGHT":"OPEN_PALM"}
        match=consensus({1:palm,2:palm})
        self.assertEqual(match,palm)
        self.assertEqual(consensus({1:palm,2:palm,3:palm}),palm)
        for other in ({"LEFT":"OPEN_PALM"},{"RIGHT":"FIST"},{},{"RIGHT":"OPEN_PALM","LEFT":"FIST"}):
            self.assertFalse(consensus({1:palm,2:other}))
        self.assertFalse(consensus({1:palm,2:palm},uncertain=True))
        events=[]
        engine=GestureEngine()
        def step(t,data,**kw):
            events.extend(engine.update(data,{"RIGHT:OPEN_PALM":binding()},0,now=t,group=(1,2),**kw))
        step(0,{})
        step(.01,match)
        step(.08,{},tracking_gap=True)
        step(.13,match)
        step(.20,match)
        self.assertFalse(events)
        step(.27,match)
        step(.34,match)
        step(.41,{},present=True)
        step(.5,match)
        step(.65,match)
        self.assertEqual(len(events),1)
        step(.7,{})
        step(.9,{})
        step(1.05,{})
        step(1.1,match)
        step(1.22,match)
        self.assertEqual(len(events),2)

    def test_new_participant_cannot_inherit_hold(self):
        engine=GestureEngine()
        bindings={"RIGHT:FIST":binding()}
        engine.update({},bindings,0,now=0,group=(1,))
        engine.update({"RIGHT":"FIST"},bindings,0,now=.02,group=(1,))
        self.assertFalse(engine.update({"RIGHT":"FIST"},bindings,0,now=.16,group=(1,2)))
        self.assertEqual(len(engine.update({"RIGHT":"FIST"},bindings,0,now=.29,group=(1,2))),1)


class OverlayTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        if not importlib.util.find_spec("cv2"):
            self.skipTest("OpenCV is not installed")
        import cv2
        from collections import deque
        from types import SimpleNamespace
        from unittest.mock import Mock
        from src.config import normalize
        from src.tracking import ParticipantTracker
        from src.vision import MediaPipeProcessor
        self.settings = normalize({"image_quality": 0, "mirror_camera": False,
                                   "face_tracking_enabled": True, "hand_overlay_enabled": True,
                                   "hand_overlay_hold_seconds": .2})
        self.boxes = [(100, 100, 200, 200), (700, 100, 800, 200)]
        self.hands = [(90, "LEFT"), (210, "RIGHT"), (690, "LEFT"), (810, "RIGHT")]
        self.white, self.blue = (255, 255, 255), (70, 184, 255)
        p = self.processor = MediaPipeProcessor.__new__(MediaPipeProcessor)
        p.cv = cv2
        p.mp = SimpleNamespace(Image=lambda **kw: kw, ImageFormat=SimpleNamespace(SRGB=1))
        p.tracker, p.pose, p.face = Mock(), Mock(), Mock()
        p.pose.detect_for_video.return_value = SimpleNamespace(pose_landmarks=[])
        p._faces = Mock()
        p.people = ParticipantTracker()
        p.face_history = deque(maxlen=3)
        p.overlay_cache = {}
        p.last_timestamp = -1

    def render(self, ms, hands, boxes=None):
        import numpy as np
        from types import SimpleNamespace
        from unittest.mock import patch
        p = self.processor
        p._faces.return_value = self.boxes if boxes is None else boxes
        p.tracker.detect_for_video.return_value = SimpleNamespace(
            hand_landmarks=[landmarks(range(4), True, .25, (x/1000, .5)) for x, _ in hands],
            handedness=[[SimpleNamespace(category_name=side, score=.98)] for _, side in hands])
        with patch("src.vision.time.monotonic", return_value=ms/1000):
            return p.process(np.zeros((600, 1000, 3), np.uint8), self.settings).rgb

    def check_faces(self, rgb):
        for (x1, y1, x2, y2), color in zip(self.boxes, (self.white, self.blue)):
            for edge in (rgb[y1, x1:x2], rgb[y2, x1:x2], rgb[y1:y2, x1], rgb[y1:y2, x2]):
                self.assertTrue((edge == color).all())

    def test_pairs_share_the_entire_face_outline_in_any_order(self):
        for i, order in enumerate(itertools.permutations(self.hands)):
            rgb = self.render(40*i, order)
            self.check_faces(rgb)
            for x, _ in self.hands:
                self.assertEqual(tuple(rgb[300, x]), self.white if x < 500 else self.blue)

    def test_one_or_no_visible_hands_never_recolors_faces(self):
        self.check_faces(self.render(0, []))
        self.render(40, self.hands)
        for ms in (120, 400):
            rgb = self.render(ms, self.hands[2:3])
            self.check_faces(rgb)
            self.assertEqual(tuple(rgb[300, 690]), self.blue)
            # Other wrists remain in their original colors until the cache expires.
            for x, color in ((90, self.white), (210, self.white), (810, self.blue)):
                self.assertEqual(tuple(rgb[300, x]), color if ms == 120 else (0, 0, 0))
        self.check_faces(self.render(700, []))
        self.check_faces(self.render(800, self.hands))

    def test_motion_and_temporary_face_loss_keep_second_person_blue(self):
        self.render(0, self.hands)
        moved = (660, 100, 760, 200)
        rgb = self.render(100, [], [moved])
        self.assertEqual(tuple(rgb[150, 660]), self.blue)
        self.boxes[1] = moved
        rgb = self.render(300, [(650, "RIGHT"), (770, "LEFT")], self.boxes[::-1])
        self.check_faces(rgb)
        for x in (650, 770):
            self.assertEqual(tuple(rgb[300, x]), self.blue)

    def test_hands_only_mode_and_ambiguous_ownership(self):
        from src.vision import participant_color
        rgb = self.render(0, self.hands[:2], [])
        for x, _ in self.hands[:2]:
            self.assertEqual(tuple(rgb[300, x]), self.white)
        self.assertNotIn(participant_color(None), [participant_color(i) for i in (1, 2, 3)])
        self.assertEqual(len({participant_color(i) for i in (1, 2, 3)}), 3)
