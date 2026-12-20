import threading
import time
import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
import numpy as np
from src.config import normalize
from src.camera import CameraController,CameraSession,State,CameraError
from src.vision import Analysis,MediaPipeProcessor,safe_close

def wait_for(predicate,timeout=3):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():return True
        time.sleep(.005)
    return bool(predicate())

class FakeFactory:
    def __init__(self):
        self.created=[];self.active=0;self.peak=0;self.start_failure=False
        self.block=None;self.opened=threading.Event();self.read_mode="normal"
        self.hand=False;self.face=True;self.virtual="virtual.ready"
        self.participants=None
    def __call__(self,settings,cancelled,report):
        self.opened.set()
        if self.block:self.block.wait(2)
        if self.start_failure:raise CameraError("simulated failure")
        self.active+=1;self.peak=max(self.peak,self.active)
        instance=FakeSession(self,settings);self.created.append(instance)
        return instance

class FakeSession:
    def __init__(self,factory,settings):
        self.factory=factory;self.settings=settings;self.closed=0;self.interrupts=0
        self.owner=threading.current_thread()
    def read(self,s,render):
        assert threading.current_thread() is self.owner
        f=self.factory
        if f.read_mode=="fail":return None
        if f.read_mode=="exception":raise RuntimeError("frame error")
        image=np.zeros((4,8,3),np.uint8) if render else None
        analysis=Analysis(image,{"LEFT":"FIST"} if f.hand else {},int(f.hand),int(f.face),f.face,True)
        if f.participants is not None:
            from src.tracking import consensus
            people=f.participants
            analysis.group=tuple(people)
            analysis.participants=people
            analysis.detected=consensus(people)
            analysis.hand_count=sum(map(len,people.values()))
            analysis.face_count=len(people)
        return analysis,(8,4),f.virtual
    def interrupt(self):self.interrupts+=1
    def close(self):
        assert threading.current_thread() is self.owner
        self.closed+=1
        self.factory.active-=1

class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.factory=FakeFactory();self.events=[]
        self.settings=normalize({"camera_fps":30,"cooldown_seconds":0,
                                 "bindings":{"LEFT:FIST":{"action":"key","target":"a","hold_seconds":.05}}})
        self.controller=CameraController(self.settings,self.factory,lambda b,s,c:self.events.append(b["target"]) or True)
        self.controller.update(self.settings)
    def tearDown(self):
        if self.factory.block:self.factory.block.set()
        self.controller.close()
        self.assertTrue(wait_for(self.controller.is_closed))
        self.assertEqual(self.factory.active,0)
        self.assertTrue(all(x.closed==1 for x in self.factory.created))
    def start(self):
        self.assertTrue(self.controller.start());self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.RUNNING and self.controller.snapshot().frame is not None))
    def test_repeated_start_stop_single_owner(self):
        for i in range(10):
            self.start();self.assertFalse(self.controller.start())
            self.controller.stop()
            self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.STOPPED))
            self.assertIsNone(self.controller.snapshot().frame)
        self.assertEqual(self.factory.peak,1);self.assertEqual(len(self.factory.created),10)
    def test_stop_during_startup(self):
        self.factory.block=threading.Event()
        self.assertTrue(self.controller.start());self.assertTrue(self.factory.opened.wait(1))
        self.controller.stop()
        self.assertEqual(self.controller.snapshot().state,State.STOPPING)
        self.assertFalse(self.controller.start())
        self.factory.block.set()
        self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.STOPPED));self.assertEqual(self.factory.active,0)
    def test_rapid_reconfigure(self):
        self.start()
        for index in range(1,9):
            self.settings["camera_id"]=str(index);self.controller.update(self.settings)
        self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.RUNNING and self.factory.created[-1].settings["camera_id"]=="8"))
        self.assertEqual(self.factory.peak,1)
    def test_initial_failure_restart(self):
        self.factory.start_failure=True;self.controller.start()
        self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.ERROR))
        self.factory.start_failure=False;self.start()
    def test_frame_exception_releases_session(self):
        self.start();self.factory.read_mode="exception"
        self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.ERROR))
        self.assertEqual(self.factory.active,0)
    def test_virtual_failure_preserves_physical(self):
        self.start();self.factory.virtual="virtual.error"
        self.assertTrue(wait_for(lambda:self.controller.snapshot().virtual=="virtual.error"))
        self.assertEqual(self.controller.snapshot().state,State.RUNNING);self.assertIsNotNone(self.controller.snapshot().frame)
    def test_disconnect_and_reconnect(self):
        self.start();self.factory.read_mode="fail"
        self.assertTrue(wait_for(lambda:self.controller.snapshot().message=="camera.reconnecting"))
        self.assertIsNone(self.controller.snapshot().frame);self.factory.read_mode="normal"
        self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.RUNNING and self.controller.snapshot().frame is not None))
        self.assertGreaterEqual(len(self.factory.created),2);self.assertEqual(self.factory.peak,1)
    def test_synchronized_actions_reach_worker_once(self):
        self.factory.participants={1:{},2:{}}
        self.start()
        self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.participants={1:{"LEFT":"FIST"},2:{"LEFT":"OPEN_PALM"}}
        self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.sync"))
        time.sleep(.15)
        self.assertEqual(self.events,[])
        self.factory.participants={1:{"LEFT":"FIST"},2:{"LEFT":"FIST"}}
        self.assertTrue(wait_for(lambda:self.events==["a"]))
        time.sleep(.2)
        self.assertEqual(self.events,["a"])

    def test_start_requires_neutral(self):
        self.factory.hand=True;self.start();time.sleep(.12);self.assertFalse(self.events)
        self.factory.hand=False
        self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.hand=True;self.assertTrue(wait_for(lambda:self.events==["a"]))
    def test_interruption_never_counts_as_hold(self):
        self.start()
        self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.hand=True
        self.factory.read_mode="fail"
        self.assertTrue(wait_for(lambda:self.controller.snapshot().frame is None))
        self.factory.read_mode="normal"
        self.assertTrue(wait_for(lambda:self.controller.snapshot().frame is not None))
        time.sleep(.12);self.assertFalse(self.events)
        self.factory.hand=False;self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.hand=True;self.assertTrue(wait_for(lambda:self.events==["a"]))
    def test_commands_active_with_hidden_preview(self):
        self.start()
        self.controller.update(self.settings,preview=False)
        self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.hand=True
        self.assertTrue(wait_for(lambda:self.events==["a"]))

    def test_obsolete_disable_flag_does_not_block_gestures(self):
        self.settings["gestures_enabled"] = False
        self.controller.update(self.settings)
        self.start()
        self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.hand=True
        self.assertTrue(wait_for(lambda:self.events==["a"]))
        self.assertNotIn("gestures_enabled",normalize(self.settings))

    def test_language_change_does_not_restart(self):
        self.start()
        for lang in ("uk","ru","pt","en"):
            self.settings["language"]=lang;self.controller.update(self.settings);time.sleep(.03)
            self.assertEqual(self.controller.snapshot().state,State.RUNNING)
            self.assertEqual(len(self.factory.created),1)
    def test_reconfiguration_resets_gesture(self):
        self.start();self.factory.hand=True;self.assertTrue(wait_for(lambda:self.events==["a"]))
        self.settings["camera_resolution"]="640x480";self.controller.update(self.settings)
        self.assertTrue(wait_for(lambda:self.controller.snapshot().state==State.RUNNING and len(self.factory.created)>1))
        time.sleep(.12);self.assertEqual(self.events,["a"])
        self.factory.hand=False;self.assertTrue(wait_for(lambda:self.controller.snapshot().commands=="recognition.ready"))
        self.factory.hand=True;self.assertTrue(wait_for(lambda:self.events==["a","a"]))
    def test_hidden_preview_not_copied(self):
        self.start();self.controller.update(self.settings,preview=False)
        self.assertTrue(wait_for(lambda:self.controller.snapshot().frame is None))
        self.assertEqual(self.controller.snapshot().state,State.RUNNING)

class SessionTests(unittest.TestCase):
    def test_cleanup_independent(self):
        session=CameraSession.__new__(CameraSession)
        phys=Mock();virt=Mock();processor=Mock();virt.close.side_effect=RuntimeError("test")
        session.cap=phys;session.virtual=virt;session.processor=processor;session.first_frame=None
        session.close();virt.close.assert_called_once();phys.release.assert_called_once();processor.close.assert_called_once()
        session.close();virt.close.assert_called_once();phys.release.assert_called_once()
    def test_virtual_send_failure_does_not_kill_preview(self):
        session=CameraSession.__new__(CameraSession)
        frame=np.zeros((3,4,3),np.uint8)
        session.cap=Mock();session.cap.read.return_value=(True,frame)
        session.virtual=Mock();session.virtual.send.side_effect=RuntimeError("test")
        session.virtual_size=(4,3);session.first_frame=None;session.virtual_status="virtual.ready";session.report=Mock()
        original=session.virtual
        session.processor=Mock();session.processor.process.return_value=Analysis(frame,{},0,0,False,False)
        analysis,size,status=session.read(normalize({}),True)
        self.assertEqual(size,(4,3));self.assertEqual(status,"virtual.error");self.assertIs(analysis.rgb,frame)
        original.close.assert_called_once();self.assertIsNone(session.virtual)
    def test_failed_probe_releases_both_backends(self):
        session=CameraSession.__new__(CameraSession);cams=[Mock(),Mock()]
        for cam in cams:cam.isOpened.return_value=True;cam.read.return_value=(False,None)
        cv=Mock();cv.VideoCapture.side_effect=cams;session.cv=cv
        with patch("src.camera.time.sleep",return_value=None), patch("src.camera.camera_sources",return_value=((700,2),(1400,0))):
            with self.assertRaises(CameraError):session._open_camera(normalize({}),lambda:False)
        for cam in cams:cam.release.assert_called_once()
    def test_size_from_real_probe_array(self):
        session=CameraSession.__new__(CameraSession);cam=Mock();cam.isOpened.return_value=True
        cam.read.return_value=(True,np.zeros((6,7,3),np.uint8))
        session.cv=Mock();session.cv.VideoCapture.return_value=cam
        with patch("src.camera.camera_sources",return_value=((700,1),)):
            got,frame=session._open_camera(normalize({}),lambda:False)
        self.assertIs(got,cam)
        self.assertEqual(frame.shape,(6,7,3))
    def test_face_failure_closes_own_handle(self):
        import collections
        p=MediaPipeProcessor.__new__(MediaPipeProcessor);p.face=Mock();p.face.detect_for_video.side_effect=RuntimeError()
        face=p.face;p.face_history=collections.deque();p.face_boxes={};p.report=Mock()
        self.assertEqual(p._faces(None,1,1,1,1,1),[]);face.close.assert_called_once();self.assertIsNone(p.face)
    def test_detector_startup_failure_releases_camera(self):
        import sys
        phys=Mock();frame=np.zeros((4,8,3),np.uint8)
        with patch.dict(sys.modules,{"cv2":Mock()}),patch.object(CameraSession,"_open_camera",return_value=(phys,frame)),patch("src.camera.MediaPipeProcessor",side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):CameraSession(normalize({}),lambda:False,Mock())
        phys.release.assert_called_once()

    def test_virtual_init_failure_retains_processor_and_physical_camera(self):
        import sys
        phys=Mock();processor=Mock();frame=np.zeros((4,8,3),np.uint8)
        provider=Mock();provider.Camera.side_effect=RuntimeError("no filter")
        processor.process.return_value=Analysis(frame,{},0,0,False,True)
        s=normalize({"virtual_camera_enabled":True})
        with patch.dict(sys.modules,{"cv2":Mock(),"pyvirtualcam":provider}),patch.object(CameraSession,"_open_camera",return_value=(phys,frame)),patch("src.camera.MediaPipeProcessor",return_value=processor):
            session=CameraSession(s,lambda:False,Mock())
            try:
                analysis,size,status=session.read(s,True)
                self.assertEqual(status,"virtual.error");self.assertIs(analysis.rgb,frame);self.assertEqual(size,(8,4))
                phys.release.assert_not_called();processor.close.assert_not_called()
            finally:session.close()
        phys.release.assert_called_once();processor.close.assert_called_once()


class CameraDeviceTests(unittest.TestCase):
    def test_merge_backends_and_reject_virtual_inputs(self):
        from src.devices import collect_devices
        def enumerate_backend(backend):
            return [
                SimpleNamespace(index=0, name="OBS Virtual Camera", path=""),
                SimpleNamespace(index=1, name="Streamer Camera Control", path=r"\\?\usb#fake#1"),
                SimpleNamespace(index=2, name="Filter", path=r"\\?\root#media#0001"),
                SimpleNamespace(index=3, name="Software camera", path=r"\\?\swd#test#0001"),
                SimpleNamespace(index=backend+4, name="USB HD",path=r"\\?\usb#vid_1388&pid_2000#serial#{"+str(backend)+"}"),
                SimpleNamespace(index=backend+5, name="USB HD",path=r"\\?\usb#vid_1388&pid_2000#other#{test}"),
                SimpleNamespace(index=backend+6, name="Integrated",path=r"\\?\acpi#int0000#01#{test}"),
            ]
        devices = collect_devices([1,2],enumerate_backend)
        self.assertEqual([d.name for d in devices], ["USB HD","USB HD","Integrated"])
        self.assertNotEqual(devices[0].uid,devices[1].uid)
        self.assertEqual(devices[0].sources,((1,5),(2,6)))
        self.assertEqual(collect_devices([2],enumerate_backend)[0].uid,devices[0].uid)

    def test_backend_fallback_uses_its_own_index(self):
        from unittest.mock import call
        session=CameraSession.__new__(CameraSession)
        cv=session.cv=Mock()
        first,second=Mock(),Mock()
        first.isOpened.return_value=False
        second.read.return_value=(True,np.zeros((4,4,3),np.uint8))
        cv.VideoCapture.side_effect=[first,second]
        with patch("src.camera.camera_sources",return_value=((700,3),(1400,1))):
            camera,_=session._open_camera(normalize({}),lambda:False)
        self.assertIs(camera,second)
        self.assertEqual(cv.VideoCapture.call_args_list,[call(3,700),call(1,1400)])
        first.release.assert_called_once()

    def test_disconnected_device_cannot_open_another_camera(self):
        session=CameraSession.__new__(CameraSession)
        session.cv=Mock()
        with patch("src.camera.camera_sources",return_value=()):
            with self.assertRaises(CameraError):
                session._open_camera(normalize({}),lambda:False)
        session.cv.VideoCapture.assert_not_called()
