"""These tests run actual third-party APIs when the environment provides them."""
import importlib.util
import os
import unittest
import tempfile
from pathlib import Path
from src.config import normalize,ConfigStore

ML=all(importlib.util.find_spec(m) is not None for m in ("cv2","mediapipe"))
QT=importlib.util.find_spec("PySide6") is not None

@unittest.skipUnless(ML,"OpenCV and MediaPipe are not installed")
class ActualVisionTests(unittest.TestCase):
    def test_real_models_blank_frame_and_unicode_overlay(self):
        # Native library failures must not abort the entire Python test suite.
        import subprocess,sys
        code="""
import cv2,numpy as np
from src.config import normalize
from src.vision import MediaPipeProcessor,draw_label
s=normalize({"face_tracking_enabled":True,"face_presence_gate":True,"mirror_camera":True,"language":"uk"})
p=MediaPipeProcessor(cv2,s,lambda:False,lambda k,a:None)
try:
    result=p.process(np.zeros((240,320,3),np.uint8),s)
    assert result.rgb.shape==(240,320,3)
    assert result.face_available and not result.detected and not result.face_present
    draw_label(result.rgb,"Ліва рука",10,10,20,(255,255,255))
    assert result.rgb.any()
finally:p.close()
"""
        result=subprocess.run([sys.executable,"-c",code],capture_output=True,text=True,timeout=60)
        if result.returncode and "CHECK in NumCPUs" in result.stderr and not Path("/sys/devices/system/cpu/online").exists():
            self.skipTest("MediaPipe native allocator aborts: Linux container omits CPU topology")
        self.assertEqual(result.returncode,0,result.stdout+"\n"+result.stderr)

    def test_real_opencv_rgb_mirror_with_mock_inference(self):
        import cv2,numpy as np
        from collections import deque
        from types import SimpleNamespace
        from unittest.mock import Mock
        from src.vision import MediaPipeProcessor
        from src.tracking import ParticipantTracker
        s=normalize({"image_quality":0,"night_vision":False,"face_tracking_enabled":False,"face_presence_gate":False,"mirror_camera":True})
        p=MediaPipeProcessor.__new__(MediaPipeProcessor)
        p.cv=cv2;p.mp=SimpleNamespace(Image=lambda **kw:kw,ImageFormat=SimpleNamespace(SRGB=1))
        p.tracker=Mock();p.tracker.detect_for_video.return_value=SimpleNamespace(hand_landmarks=[],handedness=[])
        p.face=None;p.people=ParticipantTracker();p.face_history=deque(maxlen=3);p.overlay_cache={};p.last_timestamp=-1
        p.pose=Mock();p.pose.detect_for_video.return_value=SimpleNamespace(pose_landmarks=[])
        frame=np.zeros((240,320,3),np.uint8);frame[:,0]=[11,22,33]
        a=p.process(frame,s);b=p.process(frame,s)
        self.assertTrue(np.all(a.rgb[:,-1]==[33,22,11]));self.assertTrue(a.rgb.flags.c_contiguous)
        timestamps=[c.args[1] for c in p.tracker.detect_for_video.call_args_list]
        self.assertGreater(timestamps[1],timestamps[0])
        self.assertFalse(a.detected);self.assertEqual(b.rgb.shape,(240,320,3))

@unittest.skipUnless(QT,"PySide6 is not installed")
class ActualQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def test_key_capture_plus_enter_and_modifiers(self):
        from PySide6.QtCore import Qt,QEvent
        from PySide6.QtGui import QKeyEvent
        from src.ui import KeyEdit
        w=KeyEdit()
        w.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress,Qt.Key.Key_Plus,Qt.KeyboardModifier.NoModifier,"+"))
        self.assertEqual(w.text(),"plus");w.finish()
        w.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress,Qt.Key.Key_Return,Qt.KeyboardModifier.ControlModifier))
        self.assertEqual(w.text(),"ctrl+enter");w.finish()
    def test_language_switch_preserves_running_state_bindings(self):
        from src.ui import MainWindow
        from src.camera import Snapshot,State
        class FakeController:
            def __init__(self,c):self.state=State.RUNNING
            def snapshot(self):
                return Snapshot(self.state,"camera.running",{},"virtual.ready",(640,480),30.,None,0,
                                {"LEFT":"FOUR"},1,0,"recognition.found",None,"recognition.ready")
            def update(self,*args,**kwargs):pass
            def stop(self):pass
            def close(self):pass
            def is_closed(self):return True
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d,patch("src.ui.QSystemTrayIcon.isSystemTrayAvailable",return_value=True):
            store=ConfigStore(Path(d)/"config.json")
            cfg=normalize({"bindings":{"LEFT:FOUR":{"action":"key","target":"ctrl+enter","hold_seconds":.7}}})
            w=MainWindow(store,cfg,FakeController)
            try:
                for lang in ("uk","ru","pt","cs","fr","en"):
                    w.set_language(lang)
                    self.assertEqual(w.cfg["bindings"]["LEFT:FOUR"]["target"],"ctrl+enter")
                    self.assertEqual(w.rows["LEFT:FOUR"].keys.text(),"ctrl+enter")
                    self.assertEqual(w.controller.state,State.RUNNING)
                    self.assertEqual(w.status.text(),w.t("state.RUNNING"))
                w.set_language("ru")
                w.request_quit()
                self.assertEqual(store.load()["language"],"ru")
                self.assertEqual(store.load()["bindings"]["LEFT:FOUR"]["target"],"ctrl+enter")
            finally:w.poll_timer.stop();w.save_timer.stop();w.tray.hide();w.deleteLater()

    def test_dashboard_and_configuration_transfer(self):
        import json
        from unittest.mock import patch
        from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QPushButton, QSpinBox, QDoubleSpinBox
        from src.ui import MainWindow
        with tempfile.TemporaryDirectory() as d, patch("src.ui.QSystemTrayIcon.isSystemTrayAvailable",return_value=True), \
                patch("src.ui.autostart_enabled",return_value=False), patch("src.ui.set_autostart") as startup:
            store = ConfigStore(Path(d) / "config.json")
            cfg = normalize({"bindings":{"LEFT:FOUR":{"action":"key","target":"ctrl+enter","hold_seconds":.7}},
                             "camera_fps":10})
            w = MainWindow(store, cfg)
            try:
                w.show()
                self.app.processEvents()
                from src import __version__
                self.assertIn(__version__, w.windowTitle())
                self.assertLess(w.section_button.geometry().right(), w.status.x())
                self.assertEqual((w.section_button.width(), w.section_button.height()), (102, 25))
                self.assertFalse(w.section_button.geometry().intersects(w.status.geometry()))
                self.assertFalse(w.windowIcon().pixmap(32).isNull())
                self.assertFalse(w.tray.icon().pixmap(16).isNull())
                home = w.pages.widget(0)
                self.assertFalse(home.findChildren(QCheckBox))
                labels = [label.text() for label in home.findChildren(QLabel)]
                for fragment in ("FPS", "Recognized gestures", "Virtual camera", "No capture data"):
                    self.assertFalse(any(fragment in label for label in labels))
                self.assertFalse(hasattr(w,"command_toggle"))
                w.nav.setCurrentRow(1)
                from PySide6.QtTest import QTest
                QTest.qWait(260)
                settings = w.pages.widget(1)
                self.assertEqual(len(settings.findChildren(QSpinBox)), 0)
                self.assertFalse(settings.findChildren(QDoubleSpinBox))
                self.assertFalse(w.fps.isEditable())
                self.assertEqual([w.fps.itemData(i) for i in range(w.fps.count())], [5,10,15,30])
                language = next(c for c in settings.findChildren(QComboBox) if c.findData("cs") >= 0)
                language.setCurrentIndex(language.findData("cs"))
                self.app.processEvents()
                self.assertEqual(w.nav.item(1).text(), "Nastavení")
                self.assertEqual(w.tray_menu.actions()[0].text(), "Otevřít")
                buttons = settings.findChildren(QPushButton)
                self.assertEqual([b.text() for b in buttons], ["Exportovat konfiguraci","Importovat konfiguraci"])
                self.assertEqual(buttons[0].y(),buttons[1].y())
                self.assertLess(buttons[0].x(), buttons[1].x())
                from PySide6.QtWidgets import QFileDialog
                path = Path(d) / "Moje kamera.txt"
                self.assertFalse(path.exists())
                self.assertEqual(w.theme_combo.count(),2)
                w.theme_combo.setCurrentIndex(1)
                self.assertEqual(w.cfg["theme"],"light")
                with patch.object(w,"notify"), patch.object(w,"ask",return_value=True):
                    with patch.object(QFileDialog,"exec",return_value=1), patch.object(
                            QFileDialog,"selectedFiles",return_value=[str(path)]):
                        buttons[0].click()
                        self.assertTrue(path.is_file())
                        self.assertFalse((Path(d)/"config.txt").exists())
                        w.fps.setCurrentIndex(3)
                        w.theme_combo.setCurrentIndex(0)
                        w.set_language("ru")
                        buttons[1].click()
                    self.assertEqual(w.theme_combo.currentData(),"light")
                    self.assertEqual(store.load()["theme"],"light")
                    with patch.object(QFileDialog,"exec",return_value=1), patch.object(
                            QFileDialog,"selectedFiles",return_value=[str(path.with_suffix(".json"))]):
                        self.assertIsNone(w.choose_config(True))
                        self.assertIsNone(w.choose_config(False))
                    self.assertEqual(w.lang,"cs")
                    self.assertEqual(w.fps.currentData(),10)
                    self.assertEqual(w.rows["LEFT:FOUR"].keys.text(),"ctrl+enter")
                    self.assertEqual(store.load(),w.cfg)
                    saved = store.path.read_bytes()
                    for value in ("{}", "invalid", "[]", json.dumps(dict(cfg, camera_fps=20)),
                                  json.dumps(dict(cfg, language="xx")),json.dumps(dict(cfg, schema_version=99))):
                        self.assertFalse(w.import_config(value))
                        self.assertEqual(store.path.read_bytes(),saved)
                    startup.assert_not_called()
            finally:
                w.poll_timer.stop()
                w.save_timer.stop()
                w.controller.close()
                w.tray.hide()
                w.hide()
                w.deleteLater()

    def test_hotplug_navigation_and_theme(self):
        from unittest.mock import patch
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QLabel
        from src.ui import MainWindow
        from src.devices import PhysicalCamera
        first = PhysicalCamera("a"*64,"USB webcam",((700,1),(1400,2)))
        other = PhysicalCamera("b"*64,"Front camera",((700,3),))
        with tempfile.TemporaryDirectory() as d, patch("src.ui.QSystemTrayIcon.isSystemTrayAvailable",return_value=True), \
                patch("src.ui.discover",return_value=(first,other)) as discover:
            store = ConfigStore(Path(d) / "config.json")
            w = MainWindow(store,normalize({}))
            w.device_timer.stop()
            def wait_for_scan():
                for _ in range(50):
                    QTest.qWait(20)
                    if not w.scan_pending:
                        break
                self.assertFalse(w.scan_pending)
            try:
                w.show()
                wait_for_scan()
                self.assertEqual(w.camera_combo.currentText(),first.name)
                self.assertTrue(w.start_button.isEnabled())
                self.assertFalse(any(x.text()=="Gesture control" for x in w.findChildren(QLabel)))
                w.camera_combo.setCurrentIndex(1)
                self.assertEqual(w.cfg["camera_id"], other.uid)
                discover.return_value=(first,)
                w.scan_cameras()
                wait_for_scan()
                self.assertFalse(w.start_button.isEnabled())
                self.assertEqual(w.camera_combo.currentText(),w.t("camera.disconnected"))
                discover.return_value=(other,first)
                w.scan_cameras()
                wait_for_scan()
                self.assertEqual(w.camera_combo.currentText(),other.name)
                self.assertTrue(w.start_button.isEnabled())
                w.nav.setCurrentRow(1)
                QTest.qWait(80)
                self.assertFalse(w.pages.widget(0).isVisible())
                self.assertEqual(w.pages.currentWidget().geometry(), w.pages.rect())
                for index in (2,1,3,0,1):
                    w.nav.setCurrentRow(index)
                    QTest.qWait(24)
                w.resize(780,560)
                QTest.qWait(310)
                self.assertEqual([w.pages.widget(i).isVisible() for i in range(w.pages.count())],
                                 [False, True, False, False])
                self.assertEqual(w.pages.widget(1).geometry(),w.pages.rect())
                w.section_button.click()
                QTest.qWait(300)
                self.assertEqual(w.nav_slot.width(),0)
                w.section_button.click()
                QTest.qWait(300)
                self.assertLess(w.nav_slot.geometry().right(), w.pages.x())
                w.theme_combo.setCurrentIndex(1)
                self.assertTrue(w.save())
                self.assertEqual(store.load()["theme"],"light")
                self.assertEqual(store.load()["camera_id"],other.uid)
            finally:
                w.poll_timer.stop()
                w.save_timer.stop()
                w.controller.close()
                w.tray.hide()
                w.hide()
                w.deleteLater()

    def layout_window(self):
        from unittest.mock import patch
        from src.ui import MainWindow
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        for name, result in (("QSystemTrayIcon.isSystemTrayAvailable", True), ("discover", ())):
            mock = patch("src.ui." + name, return_value=result)
            mock.start()
            self.addCleanup(mock.stop)
        window = MainWindow(ConfigStore(Path(directory.name) / "config.json"), normalize({"language": "ru"}))
        window.poll_timer.stop()
        window.device_timer.stop()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.controller.close)
        self.addCleanup(window.hide)
        self.addCleanup(window.tray.hide)
        self.addCleanup(window.save_timer.stop)
        window.show()
        self.app.processEvents()
        return window

    def test_left_navigation_replaces_the_whole_page(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = self.layout_window()
        self.assertEqual(w.section_button.x(), w.nav_slot.x())
        self.assertLess(w.nav_slot.geometry().right(), w.pages.x())

        def assert_page(index):
            self.assertEqual(w.pages.currentIndex(), index)
            self.assertEqual([i for i in range(w.pages.count()) if w.pages.widget(i).isVisible()], [index])
            self.assertEqual(w.pages.widget(index).geometry(), w.pages.rect())
            self.assertEqual(w.preview.isVisible(), index == 0)

        for index in (1, 3, 2, 1, 0):
            previous = w.pages.currentWidget()
            pos = w.nav.visualItemRect(w.nav.item(index)).center()
            QTest.mouseClick(w.nav.viewport(), Qt.MouseButton.LeftButton, pos=pos)
            page = w.pages.currentWidget()
            self.assertIsNone(previous.content.graphicsEffect())
            self.assertFalse(previous.content.isVisible())
            self.assertIsNotNone(page.content.graphicsEffect())
            assert_page(index)
            page.motion.setCurrentTime(page.motion.duration() // 2)
            assert_page(index)
            self.assertEqual(page.content.geometry(), page.rect())
        page.motion.setCurrentTime(page.motion.duration())
        self.assertIsNone(page.content.graphicsEffect())
        w.resize(1480, 820)
        w.nav.setCurrentRow(3)
        for expanded in (False, True):
            w.section_button.click()
            w.nav_motion.setCurrentTime(w.nav_motion.duration() // 2)
            self.app.processEvents()
            self.assertLess(w.navbox.x(), 0)
            self.assertEqual(w.navbox.geometry().right(), w.nav_slot.rect().right())
            assert_page(3)
            w.nav_motion.setCurrentTime(w.nav_motion.duration())
            self.app.processEvents()
            self.assertEqual(w.nav.isVisible(), expanded)
            if not expanded:
                self.assertEqual(w.pages.x(), w.section_button.x())
            assert_page(3)

    def test_transition_frames_contain_only_the_incoming_tab(self):
        from PySide6.QtCore import QEvent, QObject
        from PySide6.QtWidgets import QFrame
        w = self.layout_window()
        events = []

        class Observer(QObject):
            def eventFilter(self, obj, event):
                if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
                    events.append((w.pages.indexOf(obj), event.type()))
                return False

        observer = Observer(w)
        for i in range(w.pages.count()):
            page = w.pages.widget(i)
            page.installEventFilter(observer)
            # Each page gets a bright marker on a distinct row for pixel checks.
            patch = QFrame(page.content)
            patch.setStyleSheet("background: #ff0000")
            patch.setGeometry(120, 60 + 40 * i, 12, 12)
            patch.show()

        previous = 0
        for index in (1, 2, 3, 0):
            events.clear()
            w.nav.setCurrentRow(index)
            page = w.pages.currentWidget()
            self.assertEqual(events, [(previous, QEvent.Type.Hide), (index, QEvent.Type.Show)])
            page.motion.pause()
            positions = []
            brightness = []
            for t in (0, 60, 120, page.motion.duration()):
                page.motion.setCurrentTime(t)
                frame = w.pages.grab().toImage()
                scale = frame.devicePixelRatio()
                def red(x, tab):
                    color = frame.pixelColor(round(x * scale), round((66 + 40 * tab) * scale))
                    return color.red() - color.green()
                row = [red(x, index) for x in range(80, 140)]
                positions.append(row.index(max(row)))
                brightness.append(max(row))
                self.assertLess(max(red(x, previous) for x in range(80, 140)), 10)
            self.assertTrue(all(a < b for a, b in zip(positions, positions[1:])))
            self.assertTrue(all(a < b for a, b in zip(brightness, brightness[1:])))
            self.assertEqual(page.content.geometry(), w.pages.rect())
            previous = index

    def test_live_scroll_regions_animate_with_their_tab(self):
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QFrame, QScrollArea
        if self.app.platformName() != "offscreen":
            self.skipTest("Requires the Qt offscreen window buffer")
        w = self.layout_window()

        def marker(parent):
            block = QFrame(parent)
            block.setStyleSheet("background: #ff0000")
            block.setGeometry(100, 60, 12, 12)
            block.show()
            return block

        for index in (1, 2, 3, 0):
            with self.subTest(tab=index):
                page = w.pages.widget(index)
                scroll = page.findChild(QScrollArea)
                block = marker(scroll.widget() if scroll else page.content)
                reference = marker(page.content) if index == 0 else None
                w.nav.setCurrentRow(index)
                page.motion.pause()
                for ms in (0, 60, 120, page.motion.duration()):
                    page.motion.setCurrentTime(ms)
                    QTest.qWait(8)
                    # QWidget.grab() forces a repaint and conceals stale regions.
                    origin = w.mapToGlobal(QPoint(0, 0))
                    frame = w.screen().grabWindow(0, origin.x(), origin.y(), w.width(), w.height()).toImage()
                    self.assertFalse(frame.isNull())
                    scale = frame.devicePixelRatio()
                    progress = page.fade.progress if page.fade else 1.0

                    def strength(widget):
                        point = widget.mapTo(w, QPoint(6, 6))
                        x = round((point.x() - 32 * (1 - progress)) * scale)
                        color = frame.pixelColor(x, round(point.y() * scale))
                        return color.red() - color.green()

                    expected = 255 * (0.1 + 0.9 * progress)
                    self.assertAlmostEqual(strength(block), expected, delta=5)
                    if reference:
                        self.assertAlmostEqual(strength(block), strength(reference), delta=2)

    def test_import_during_transition_keeps_the_same_tab(self):
        w = self.layout_window()
        w.nav.setCurrentRow(1)
        current = w.pages.currentWidget()
        old = current.content
        current.motion.setCurrentTime(80)
        w.build_config_pages()
        self.assertIs(current, w.pages.currentWidget())
        self.assertFalse(old.isVisible())
        self.assertIsNone(old.graphicsEffect())
        self.assertTrue(current.content.isVisible())
        self.assertEqual(current.content.geometry(), w.pages.rect())
        self.assertEqual([i for i in range(4) if w.pages.widget(i).isVisible()], [1])

    def test_compact_recognition(self):
        from dataclasses import replace
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QLabel
        from src.camera import State
        from src.config import LANGUAGES
        w = self.layout_window()
        home = w.pages.widget(0)
        w.resize(780, 560)
        for lang in LANGUAGES:
            w.set_language(lang)
            self.app.processEvents()
            self.assertLess(w.recognition.width(), 300)
            self.assertLess(w.recognition.height(), 205)
            self.assertTrue(w.section_button.fontMetrics().horizontalAdvance(w.section_button.text()) <=
                            w.section_button.width() - 18)
            snap = replace(w.controller.snapshot(), state=State.RUNNING, message="camera.running",
                           tracking="recognition.found", commands="recognition.sync", hands=6, faces=3,
                           participants={n: {"LEFT": "OPEN_PALM", "RIGHT": "THUMB_UP"} for n in (1, 2, 3)},
                           action=("action.done", {"binding": "BOTH:OPEN_PALM"}))
            w.render_snapshot(snap)
            self.app.processEvents()
            self.app.processEvents()
            corner = w.recognition.mapTo(home, QPoint(0, 0))
            self.assertTrue(home.rect().contains(w.recognition.rect().translated(corner)))
            previous = -1
            for label in sorted(w.recognition.findChildren(QLabel), key=lambda x: x.y()):
                self.assertGreater(label.y(), previous)
                self.assertTrue(w.recognition.rect().contains(label.geometry()))
                self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
                self.assertGreaterEqual(label.width(), label.minimumSizeHint().width())
                previous = label.geometry().bottom()
            w.render_snapshot(replace(snap, commands="recognition.ready"))
            self.app.processEvents()
            self.assertEqual(w.recognition.mapTo(home, QPoint(0, 0)), corner)

    def test_hidden_scrollbars_preserve_wheel_and_pixel_input_on_every_page(self):
        from dataclasses import replace
        from PySide6.QtCore import Qt, QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QScrollArea
        from PySide6.QtTest import QTest
        w = self.layout_window()
        w.resize(780, 560)
        w.script_list.addItems([str(i) for i in range(80)])
        w.render_snapshot(replace(w.controller.snapshot(), participants={
            i: {"LEFT": "OPEN_PALM", "RIGHT": "THUMB_UP"} for i in range(1, 16)}))
        for index in range(w.pages.count()):
            page = w.pages.widget(index)
            w.pages.setCurrentIndex(index)
            QTest.qWait(30)
            view = w.script_list if index == 3 else page.findChild(QScrollArea)
            bar = view.verticalScrollBar()
            self.assertTrue(view.isVisible())
            self.assertFalse(bar.isVisible())
            self.assertFalse(view.horizontalScrollBar().isVisible())
            self.assertEqual(view.horizontalScrollBar().maximum(), 0)
            self.assertGreater(bar.maximum(), 0)
            viewport = view.viewport()
            pos = QPoint(8, 8)
            for pixels, angle in ((0, -120), (-24, 0)):
                bar.setValue(0)
                event = QWheelEvent(QPointF(pos), QPointF(viewport.mapToGlobal(pos)),
                                    QPoint(0, pixels), QPoint(0, angle), Qt.MouseButton.NoButton,
                                    Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False)
                self.app.sendEvent(viewport, event)
                self.assertGreater(bar.value(), 0, (index, pixels, angle))
                self.assertFalse(bar.isVisible())

    def test_french_and_platform_configuration_dialogs(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QFileDialog, QPushButton
        w = self.layout_window()
        w.nav.setCurrentRow(1)
        w.language_combo.setCurrentIndex(w.language_combo.findData("fr"))
        self.app.processEvents()
        self.assertEqual(w.language_combo.currentText(), "Français")
        self.assertEqual([w.nav.item(i).text() for i in range(4)],
                         ["Accueil", "Paramètres", "Raccourcis", "Mes scripts"])
        self.assertEqual(w.tray_menu.actions()[0].text(), "Ouvrir")
        self.assertEqual(w.fps.itemText(3), "30 i/s")
        self.assertEqual(w.rows["LEFT:FIST"].clear.text(), "Effacer")
        self.assertEqual(w.theme_combo.itemText(1), "Clair")
        self.assertTrue(w.save())
        self.assertEqual(w.store.load()["language"], "fr")
        buttons = w.pages.currentWidget().findChildren(QPushButton)
        self.assertEqual([b.text() for b in buttons], ["Exporter la configuration", "Importer une configuration"])
        for saving in (True, False):
            def inspect(dialog):
                self.assertFalse(dialog.testOption(QFileDialog.Option.DontUseNativeDialog))
                self.assertEqual(dialog.defaultSuffix(), "txt")
                self.assertEqual(dialog.nameFilters(), ["Configuration (*.txt)"])
                self.assertEqual(dialog.acceptMode(), QFileDialog.AcceptSave if saving else QFileDialog.AcceptOpen)
                self.assertEqual(dialog.fileMode(), QFileDialog.AnyFile if saving else QFileDialog.ExistingFile)
                if saving:
                    self.assertEqual(Path(dialog.selectedFiles()[0]).name, "config.txt")
                return 0
            with patch.object(QFileDialog, "exec", inspect):
                self.assertIsNone(w.choose_config(saving))
        w.set_language("cs")
        self.assertEqual(w.nav.item(1).text(), "Nastavení")
