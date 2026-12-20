"""Qt view: only widgets, translations and asynchronous controller commands."""
from __future__ import annotations
import copy
import logging
import os
import time
from queue import SimpleQueue
from pathlib import Path
from PySide6.QtCore import Qt, QObject, QPointF, QRect, QEvent, QTimer, QTranslator, QLibraryInfo, QSignalBlocker
from PySide6.QtCore import QVariantAnimation, QEasingCurve, QThreadPool
from PySide6.QtGui import QPalette, QColor, QAction, QImage, QPixmap, QIcon
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QLabel,QPushButton,QCheckBox,QComboBox,
    QDoubleSpinBox,QSlider,QLineEdit,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QStackedWidget,QGraphicsEffect,
    QAbstractItemView,QScrollArea,QListWidget,QListWidgetItem,QFileDialog,QMessageBox,QSystemTrayIcon,QMenu,QSizePolicy)
from .actions import VK, parse_keys, serialize_keys, key_order, normalized_url, ActionError
from . import __version__
from .camera import CameraController, State
from .devices import discover
from .config import ConfigStore, HANDS, GESTURES, ACTIONS, LANGUAGES, SCRIPT_EXTENSIONS, normalize
from .localization import tr, LANGUAGE_NAMES, translate_binding
from .paths import ICON
from .config import FPS_OPTIONS, export_config, parse_export
from .platform_windows import autostart_enabled,set_autostart

log=logging.getLogger("scc")
COLORS = {
    "dark": dict(bg="#171819", panel="#222426", field="#101113", button="#303337",
                 hover="#40454a", border="#505459", text="#f2f3f4", muted="#c3c8cc",
                 selection="#435f79", accent="#b3c9df", disabled="#91979d",
                 good="#63f2b2", error="#ff8094"),
    "light": dict(bg="#f0f2f4", panel="#ffffff", field="#fafbfc", button="#e6eaee",
                  hover="#d6e0e9", border="#aeb8c2", text="#1c252f", muted="#414e5a",
                  selection="#335f87", accent="#416b91", disabled="#64717d",
                  good="#00663e", error="#ad1732"),
}
STYLE = """
QWidget {color:%(text)s;font-family:'Segoe UI';font-size:13px;selection-background-color:%(selection)s;selection-color:white}
QMainWindow,QDialog,QMessageBox,QScrollArea,QStackedWidget {background:%(bg)s}
QFrame#panel {background:%(panel)s;border:1px solid %(border)s;border-radius:12px}
QLabel,QCheckBox,QSlider,QFrame#panel QStackedWidget {background:transparent}
QLabel#panelTitle {color:%(muted)s;font-weight:700}
QLabel#preview {background:%(field)s;border:1px dashed %(border)s;border-radius:8px}
QPushButton,QToolButton {background:%(button)s;border:1px solid %(border)s;border-radius:7px;padding:8px}
QPushButton:hover,QToolButton:hover {background:%(hover)s;border-color:%(accent)s}
QPushButton:pressed,QPushButton:checked {background:%(selection)s;color:white}
QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox,QAbstractItemView,QMenu {
 background:%(field)s;border:1px solid %(border)s;border-radius:6px;padding:5px}
QAbstractItemView::item:selected,QMenu::item:selected {background:%(selection)s;color:white}
QMenu::item {padding:6px 16px}
QWidget:disabled {color:%(disabled)s}
QLineEdit[invalid="true"] {border:1px solid %(error)s}
QSlider::groove:horizontal {height:6px;background:%(border)s;border-radius:3px}
QSlider::sub-page:horizontal {background:%(accent)s;border-radius:3px}
QSlider::handle:horizontal {background:%(accent)s;width:14px;margin:-5px 0;border-radius:7px}
QCheckBox {spacing:8px}
QCheckBox::indicator:unchecked {background:%(field)s;border:1px solid %(border)s;border-radius:3px}
QCheckBox::indicator {width:14px;height:14px}
QScrollArea {border:0}
QToolTip {color:%(text)s;background:%(panel)s;border:1px solid %(border)s;padding:4px}
"""


class HiddenScrollbars(QObject):
    """Keep normal wheel and keyboard input and support pixel-only trackpad events."""

    def __init__(self, view):
        super().__init__(view)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        if isinstance(view, QAbstractItemView):
            view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        view.viewport().installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Wheel and not event.pixelDelta().isNull():
            view = self.parent()
            delta = event.pixelDelta()
            moved = False
            for bar, step in ((view.horizontalScrollBar(), delta.x()), (view.verticalScrollBar(), delta.y())):
                old = bar.value()
                bar.setValue(old - step)
                moved |= old != bar.value()
            if moved:
                event.accept()
                return True
        return False


def page_scroll_area(content):
    """Keep scrollable content in the same animation as its parent page."""
    area = QScrollArea()
    HiddenScrollbars(area)
    area.setWidgetResizable(True)
    area.setWidget(content)
    # setWidget enables auto-fill. Qt then skips this opaque child region
    # when repainting the parent effect. The page already paints a solid base.
    content.setAutoFillBackground(False)
    return area


NAV_WIDTH = 158
CONTROL_WIDTH = 258


class PageEntrance(QGraphicsEffect):
    """Composite only the incoming page against a freshly painted background."""

    def __init__(self, page):
        super().__init__(page)
        self.progress = 0.0

    def advance(self, progress):
        self.progress = progress
        self.update()

    def draw(self, painter):
        # Clear the entire viewport, including the strip exposed by the slide.
        painter.save()
        painter.fillRect(self.sourceBoundingRect(), self.parent().palette().window())
        painter.setOpacity(0.1 + 0.9 * self.progress)
        frame = self.sourcePixmap()
        scale = frame.devicePixelRatio()
        offset = round(-32 * (1 - self.progress) * scale) / scale
        painter.drawPixmap(QPointF(offset, 0), frame)
        painter.restore()


class TabViewport(QWidget):
    """Clip the incoming content while the stack keeps a single full-size page."""

    def __init__(self, content):
        super().__init__()
        self.setAutoFillBackground(True)
        self.content = None
        self.fade = None
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(240)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.motion.finished.connect(self.finish)
        self.replace_content(content)

    def replace_content(self, content):
        # Keep the selected stack index stable during a configuration import.
        if self.content is not None:
            self.content.hide()
            self.finish()
            self.content.deleteLater()
        self.content = content
        content.setParent(self)
        content.setGeometry(self.rect())
        content.show()

    def enter(self):
        self.fade = PageEntrance(self.content)
        self.content.setGraphicsEffect(self.fade)
        self.motion.valueChanged.connect(self.fade.advance)
        self.motion.start()

    def finish(self):
        self.motion.stop()
        if self.fade is not None:
            self.content.setGraphicsEffect(None)
            self.fade = None

    def hideEvent(self, event):
        self.finish()
        super().hideEvent(event)

    def resizeEvent(self, event):
        self.content.resize(event.size())
        super().resizeEvent(event)


class NoWheelCombo(QComboBox):
    def __init__(self):
        super().__init__()
        HiddenScrollbars(self.view())

    def wheelEvent(self,event):
        if self.view().isVisible():super().wheelEvent(event)
        else:event.ignore()

class HoldSpinBox(QDoubleSpinBox):
    def wheelEvent(self,event):
        event.ignore()


class NoWheelSlider(QSlider):
    def wheelEvent(self,event):event.ignore()

def _qkey(name):
    return getattr(Qt.Key,"Key_"+name,None)

def key_from_event(event):
    key=event.key();mod=event.modifiers()
    if mod & Qt.KeyboardModifier.KeypadModifier:
        keypad={_qkey(str(i)):"num"+str(i) for i in range(10)}
        keypad.update({_qkey("Plus"):"num_add",_qkey("Minus"):"num_subtract",_qkey("Asterisk"):"num_multiply",
                       _qkey("Slash"):"num_divide",_qkey("Period"):"num_decimal",_qkey("Comma"):"num_decimal",
                       _qkey("Enter"):"num_enter",_qkey("Return"):"num_enter"})
        if key in keypad:return keypad[key]
    sided={0xA0:"lshift",0xA1:"rshift",0xA2:"lctrl",0xA3:"rctrl",0xA4:"lalt",0xA5:"ralt",0x5B:"lwin",0x5C:"rwin"}
    native=int(event.nativeVirtualKey())
    scan=int(event.nativeScanCode())
    if key==_qkey("Shift"):return sided.get(native,"rshift" if scan==0x36 else "lshift" if scan==0x2a else "shift")
    if key==_qkey("Control"):return sided.get(native,"rctrl" if scan in (0x11d,0xe01d) else "lctrl" if scan==0x1d else "ctrl")
    if key in (_qkey("Alt"),_qkey("AltGr")):return sided.get(native,"ralt" if key==_qkey("AltGr") or scan in (0x138,0xe038) else "alt")
    if key==_qkey("Meta"):return sided.get(native,"win")
    mapping={"Return":"enter","Enter":"enter","Tab":"tab","Backtab":"tab","Space":"space","Escape":"esc",
             "Backspace":"backspace","Delete":"delete","Insert":"insert","Home":"home","End":"end","PageUp":"pageup","PageDown":"pagedown",
             "Up":"up","Down":"down","Left":"left","Right":"right","CapsLock":"capslock","NumLock":"numlock","ScrollLock":"scrolllock",
             "Print":"printscreen","Pause":"pause","Plus":"plus","Equal":"=","Minus":"-","Comma":",","Period":".",
             "Slash":"/","Semicolon":";","QuoteLeft":"`","BracketLeft":"[","BracketRight":"]","Backslash":"\\","Apostrophe":"'"}
    mapping.update({chr(65+i):chr(97+i) for i in range(26)})
    mapping.update({str(i):str(i) for i in range(10)})
    mapping.update({f"F{i}":f"f{i}" for i in range(1,25)})
    for name,value in mapping.items():
        if key==_qkey(name):return value
    # Native VK preserves physical letter key under non-Latin keyboard layouts.
    if 0x41<=native<=0x5a:return chr(native+32)
    return None

class KeyEdit(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.capturing=False;self._keys=[]
        self.timer=QTimer(self);self.timer.setSingleShot(True)
        self.timer.setInterval(850);self.timer.timeout.connect(self.finish)

    def finish(self):
        self.timer.stop();self.capturing=False;self._keys=[]

    def event(self,event):
        if event.type()==QEvent.Type.ShortcutOverride and self.hasFocus():
            event.accept();return True
        if event.type()==QEvent.Type.KeyPress and self.hasFocus():
            self.keyPressEvent(event);return True
        return super().event(event)

    def keyPressEvent(self,event):
        if event.isAutoRepeat():event.accept();return
        key=key_from_event(event)
        if key is None:
            event.accept();return
        if not self.capturing:self._keys=[];self.capturing=True
        mods=event.modifiers()
        groups=((Qt.KeyboardModifier.ControlModifier,("ctrl","lctrl","rctrl")),
                (Qt.KeyboardModifier.AltModifier,("alt","lalt","ralt")),
                (Qt.KeyboardModifier.ShiftModifier,("shift","lshift","rshift")),
                (Qt.KeyboardModifier.MetaModifier,("win","lwin","rwin")))
        for flag,group in groups:
            if mods & flag and key not in group and not set(group)&set(self._keys) and len(self._keys)<3:self._keys.append(group[0])
        if key not in self._keys and len(self._keys)<3:self._keys.append(key)
        self.setText(serialize_keys(key_order(self._keys)))
        self.timer.start();event.accept()

    def focusOutEvent(self,event):
        self.finish();super().focusOutEvent(event)

class ScriptList(QListWidget):
    def __init__(self,accept_paths):
        super().__init__();self.accept_paths=accept_paths;self.setAcceptDrops(True)
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls():event.acceptProposedAction()
        else:event.ignore()
    def dragMoveEvent(self,event):
        if event.mimeData().hasUrls():event.acceptProposedAction()
        else:event.ignore()
    def dropEvent(self,event):
        self.accept_paths([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()

class BindingRow:
    def __init__(self,window,key,binding,layout,row):
        self.window=window;self.key=key;self.target=binding["target"];self.updating=True
        self.action=NoWheelCombo()
        for code in ACTIONS:self.action.addItem("",code)
        self.action.setCurrentIndex(self.action.findData(binding["action"]))
        self.stack=QStackedWidget();self.text=QLineEdit();self.keys=KeyEdit();self.scripts=NoWheelCombo()
        self.scripts.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.scripts.setMinimumContentsLength(7)
        self.stack.addWidget(self.text);self.stack.addWidget(self.keys);self.stack.addWidget(self.scripts)
        self.hold=HoldSpinBox();self.hold.setRange(.05,5.);self.hold.setDecimals(2);self.hold.setSingleStep(.05);self.hold.setValue(binding["hold_seconds"])
        self.clear=QPushButton();self.clear.setMaximumWidth(105)
        layout.addWidget(self.action,row,1);layout.addWidget(self.stack,row,2);layout.addWidget(self.hold,row,3);layout.addWidget(self.clear,row,4)
        window.bind(self.clear.setText,"bindings.clear")
        window.bind(self.text.setPlaceholderText,"bindings.target_hint")
        window.bind(self.keys.setPlaceholderText,"bindings.key_hint")
        window.bind(self.keys.setToolTip,"bindings.key_hint")
        self.action.currentIndexChanged.connect(self.action_changed)
        self.text.textChanged.connect(self.changed);self.keys.textChanged.connect(self.changed)
        self.scripts.currentIndexChanged.connect(self.changed);self.hold.valueChanged.connect(self.changed)
        self.clear.clicked.connect(self.clear_target)
        self.set_target(binding["target"])
        self.updating=False

    def set_target(self,target):
        self.target=target
        action=self.action.currentData()
        self.stack.setCurrentIndex(1 if action=="key" else 2 if action=="script" else 0)
        if action=="script":self.refresh_scripts()
        elif action=="key":self.keys.setText(target)
        else:self.text.setText(target)
        self.stack.setEnabled(action!="none");self.clear.setEnabled(action!="none")

    def refresh_scripts(self):
        prior=self.updating;self.updating=True
        self.scripts.clear();self.scripts.addItem(self.window.t("bindings.script_hint"),"")
        for entry in self.window.cfg["scripts"]:
            self.scripts.addItem(entry["name"],entry["path"])
        idx=self.scripts.findData(self.target)
        if idx<0 and self.target:
            # Preserve a legacy name/path even when not currently registered; worker validates it.
            self.scripts.addItem(self.target,self.target);idx=self.scripts.count()-1
        self.scripts.setCurrentIndex(max(0,idx));self.updating=prior

    def translate(self):
        for i in range(self.action.count()):self.action.setItemText(i,self.window.t("action."+self.action.itemData(i)))
        self.scripts.setItemText(0,self.window.t("bindings.script_hint")) if self.scripts.count() else None
        self.hold.setSuffix(self.window.t("common.seconds"))

    def action_changed(self,*_):
        if self.updating:return
        self.updating=True;self.set_target("");self.updating=False;self.changed()

    def clear_target(self):
        self.updating=True;self.set_target("");self.updating=False;self.changed()

    def changed(self,*_):
        if self.updating:return
        action=self.action.currentData()
        self.target=self.keys.text() if action=="key" else self.scripts.currentData() or "" if action=="script" else self.text.text()
        self.check()
        self.window.cfg["bindings"][self.key].update(action=action,target=self.target,hold_seconds=self.hold.value())
        self.window.changed()

    def check(self):
        invalid=False
        if self.target.strip():
            try:
                if self.action.currentData()=="key":parse_keys(self.target)
                elif self.action.currentData()=="url":normalized_url(self.target)
            except ActionError:invalid=True
        widget=self.keys if self.action.currentData()=="key" else self.text
        widget.setProperty("invalid",invalid)
        widget.style().unpolish(widget);widget.style().polish(widget)
        if invalid:widget.setToolTip(self.window.t("error.invalid_binding"))
        elif widget is self.keys:widget.setToolTip(self.window.t("bindings.key_hint"))
        else:widget.setToolTip(self.window.t("bindings.target_hint"))

class MainWindow(QMainWindow):
    def __init__(self,store:ConfigStore,config,controller_factory=CameraController):
        super().__init__()
        self.store=store;self.cfg=copy.deepcopy(config);self.lang=self.cfg["language"]
        self.static=[];self.rows={};self._building=True;self._dirty=False;self._quitting=False
        self._quit_started=0;self._last_frame_id=-1;self._last_pixmap=None
        self._save_status="settings.saved";self._qt_translator=None
        self.controller=controller_factory(self.cfg)
        self.devices = None
        self.scan_results = SimpleQueue()
        self.scan_pending = False
        self.apply_theme()
        self.resize(1020,740);self.setMinimumSize(780,560)
        self.setWindowIcon(QIcon(str(ICON)))
        self.build()
        self.tray_setup()
        self.save_timer=QTimer(self);self.save_timer.setSingleShot(True);self.save_timer.setInterval(350);self.save_timer.timeout.connect(self.save)
        self.poll_timer=QTimer(self);self.poll_timer.setInterval(33);self.poll_timer.timeout.connect(self.poll);self.poll_timer.start()
        self._building=False
        self.hotplug_timer = QTimer(self)
        self.hotplug_timer.setSingleShot(True)
        self.hotplug_timer.setInterval(650)
        self.hotplug_timer.timeout.connect(self.scan_cameras)
        self.device_timer = QTimer(self)
        self.device_timer.timeout.connect(self.scan_cameras)
        self.device_timer.start(15000)
        self.scan_cameras()
        self.apply_language()
        self.update_controller()
        if store.notices:
            self._save_status="settings.saving";self._dirty=True;self.save()
            QTimer.singleShot(0,lambda:self.notify(store.notices[-1]))

    def apply_theme(self):
        app = QApplication.instance()
        colors = COLORS[self.cfg["theme"]]
        palette = QPalette()
        for role, key in (("Window","bg"), ("Base","field"), ("AlternateBase","panel"),
                          ("WindowText","text"), ("Text","text"), ("Button","button"),
                          ("ButtonText","text"), ("ToolTipBase","panel"), ("ToolTipText","text"),
                          ("Highlight","selection"), ("HighlightedText","white"), ("Link","accent"),
                          ("PlaceholderText","disabled")):
            palette.setColor(getattr(QPalette.ColorRole, role), QColor(colors.get(key, key)))
        for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["disabled"]))
        app.setPalette(palette)
        app.setStyleSheet(STYLE % colors)
        self._status_color = None

    def change_theme(self):
        self.cfg["theme"] = self.theme_combo.currentData()
        self.apply_theme()
        self.changed()

    def nativeEvent(self, event_type, message):
        if os.name == "nt" and hasattr(self, "device_timer"):
            from ctypes import wintypes
            # Debounce Windows device-change broadcasts while drivers initialize.
            if wintypes.MSG.from_address(int(message)).message == 0x0219:
                self.hotplug_timer.start()
        return super().nativeEvent(event_type, message)

    def scan_cameras(self):
        if self.scan_pending or self._quitting:
            return
        self.scan_pending = True
        results = self.scan_results

        def scan():
            try:
                results.put(discover())
            except Exception:
                results.put(None)

        QThreadPool.globalInstance().start(scan)

    def refresh_cameras(self):
        with QSignalBlocker(self.camera_combo):
            combo = self.camera_combo
            combo.clear()
            selected = self.cfg["camera_id"]
            if self.devices is None:
                combo.addItem(self.t("camera.scanning" if self.scan_pending else "camera.failed"), "")
                combo.setEnabled(False)
                return
            for number, camera in enumerate(self.devices, 1):
                name = camera.name or self.t("camera.unnamed", number=number)
                if camera.name and sum(d.name == name for d in self.devices) > 1:
                    name += f" ({number})"
                combo.addItem(name, camera.uid)
            if selected and combo.findData(selected) < 0:
                combo.insertItem(0, self.t("camera.disconnected"), selected)
                combo.model().item(0).setEnabled(False)
            elif not self.devices:
                combo.addItem(self.t("camera.empty"), "")
            elif not selected:
                preferred = self.cfg["camera_index"]
                chosen = next((d for d in self.devices if d.sources[0][1] == preferred), self.devices[0])
                selected = self.cfg["camera_id"] = chosen.uid
                if not self._building:
                    self.changed()
            combo.setCurrentIndex(max(0, combo.findData(selected)))
            combo.setEnabled(bool(self.devices))

    def select_camera(self):
        uid = self.camera_combo.currentData()
        device = next((d for d in self.devices or () if d.uid == uid), None)
        if device:
            self.cfg["camera_index"] = device.sources[0][1]
            self.set_value("camera_id", uid)
            self.refresh_cameras()

    def toggle_sections(self, expanded):
        self.nav.setEnabled(expanded)
        self.nav_motion.stop()
        self.nav_motion.setStartValue(self.nav_slot.width())
        self.nav_motion.setEndValue(NAV_WIDTH if expanded else 0)
        self.nav_motion.start()

    def set_nav_width(self, width):
        self.nav_slot.setFixedWidth(width)
        self.nav_slot.setVisible(width > 0)

    def t(self,key,**args):return tr(self.lang,key,**args)
    def bind(self,setter,key):
        self.static.append((setter,key));setter(self.t(key))
    def label(self,key,wrap=False):
        w=QLabel();w.setWordWrap(wrap);self.bind(w.setText,key);return w
    def button(self,key,fn):
        w=QPushButton();self.bind(w.setText,key);w.clicked.connect(fn);return w
    def panel(self,key,layout):
        frame=QFrame();frame.setObjectName("panel");box=QVBoxLayout(frame)
        title=self.label(key);title.setObjectName("panelTitle");box.addWidget(title)
        layout.addWidget(frame);return box
    def scroll(self):
        page = QWidget()
        inner = QWidget()
        body = QVBoxLayout(inner)
        QVBoxLayout(page).addWidget(page_scroll_area(inner))
        return page, body

    def build(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        head = QHBoxLayout()
        self.section_button = self.button("nav.sections",self.toggle_sections)
        self.section_button.setCheckable(True)
        self.section_button.setChecked(True)
        self.section_button.setFixedSize(102, 25)
        self.section_button.setStyleSheet("padding:2px 8px;text-align:center")
        head.addWidget(self.section_button)
        head.addStretch()
        self.status = QLabel()
        head.addWidget(self.status)
        self.force_button = self.button("shutdown.force",self.force_quit)
        self.force_button.hide()
        head.addWidget(self.force_button)
        outer.addLayout(head)
        row = QHBoxLayout()
        self.nav_slot = QWidget()
        self.nav_slot.setFixedWidth(NAV_WIDTH)
        self.nav_motion = QVariantAnimation(self)
        self.nav_motion.setDuration(220)
        self.nav_motion.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.nav_motion.valueChanged.connect(self.set_nav_width)
        self.navbox = QFrame(self.nav_slot)
        self.navbox.setObjectName("panel")
        self.nav_slot.installEventFilter(self)
        self.nav = QListWidget()
        HiddenScrollbars(self.nav)
        QVBoxLayout(self.navbox).addWidget(self.nav)
        row.addWidget(self.nav_slot)

        self.pages = QStackedWidget()
        row.addWidget(self.pages, 1)
        outer.addLayout(row,1)
        for key in ("nav.home","nav.settings","nav.bindings","nav.scripts"):
            item=QListWidgetItem();self.nav.addItem(item);self.bind(item.setText,key)
        self.pages.addWidget(TabViewport(self.dashboard()))
        self.page_labels = []
        self.build_config_pages()
        self.nav.currentRowChanged.connect(self.page_changed);self.nav.setCurrentRow(0)
        self.setCentralWidget(root)

    def build_config_pages(self):
        # Replace only the configuration views. Keep the camera, tray and timers alive.
        prior = self._building
        self._building = True
        self.static = [pair for pair in self.static if pair not in self.page_labels]
        self.rows.clear()
        start = len(self.static)
        for index, build in enumerate((self.settings, self.bindings_page, self.scripts_page), 1):
            if index < self.pages.count():
                self.pages.widget(index).replace_content(build())
            else:
                self.pages.addWidget(TabViewport(build()))
        self.page_labels = self.static[start:]
        self._building = prior

    def dashboard(self):
        page=QWidget()
        outer=QHBoxLayout(page)
        outer.setSizeConstraint(QHBoxLayout.SizeConstraint.SetNoConstraint)
        left=QVBoxLayout()
        outer.addLayout(left,1)
        box=self.panel("camera.preview",left)
        self.preview=QLabel();self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);self.preview.setWordWrap(True);self.preview.setMinimumSize(288,220)
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Expanding);self.preview.setObjectName("preview")
        self.preview.installEventFilter(self)
        box.addWidget(self.preview,1)
        column=QWidget()
        column.setFixedWidth(CONTROL_WIDTH)
        outer.addWidget(column)
        right=QVBoxLayout(column)
        right.setContentsMargins(0,0,0,0)
        self.start_button=QPushButton()
        self.start_button.clicked.connect(self.toggle_camera)
        right.addWidget(self.start_button)
        self.command_status=QLabel()
        self.command_status.setWordWrap(True)
        self.command_status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        right.addWidget(self.command_status)
        detail=QWidget()
        dl=QVBoxLayout(detail)
        dl.setContentsMargins(0,0,0,0)
        b=self.panel("recognition.title",dl)
        self.recognition=b.parentWidget()
        b.setContentsMargins(10,8,10,8)
        b.setSpacing(2)
        self.values={}
        for key in ("recognition.gesture","recognition.hand","recognition.tracking","recognition.last"):
            b.addSpacing(2)
            b.addWidget(self.label(key))
            val=QLabel()
            val.setTextFormat(Qt.TextFormat.PlainText)
            val.setWordWrap(True)
            val.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            val.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Minimum)
            b.addWidget(val)
            self.values[key]=val
        dl.addStretch()
        right.addWidget(page_scroll_area(detail), 1)
        return page

    def settings(self):
        page,layout=self.scroll();box=self.panel("settings.title",layout)
        def control(key,w):
            box.addWidget(self.label(key));box.addWidget(w)
        self.language_combo = lang = NoWheelCombo()
        for code in LANGUAGES:lang.addItem(LANGUAGE_NAMES[code],code)
        lang.setCurrentIndex(lang.findData(self.lang));lang.currentIndexChanged.connect(lambda _:self.set_language(lang.currentData()));control("settings.language",lang)
        auto=QCheckBox();self.bind(auto.setText,"settings.autostart")
        try:auto.setChecked(autostart_enabled())
        except OSError:log.exception("Startup registry query failed")
        auto.toggled.connect(lambda checked:self.change_autostart(auto,checked));box.addWidget(auto)
        self.theme_combo = NoWheelCombo()
        for code in ("dark", "light"):
            self.theme_combo.addItem(self.t("settings."+code), code)
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(self.cfg["theme"]))
        self.theme_combo.currentIndexChanged.connect(self.change_theme)
        control("settings.theme",self.theme_combo)
        self.camera_combo = NoWheelCombo()
        self.camera_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.camera_combo.setMinimumContentsLength(16)
        self.camera_combo.currentIndexChanged.connect(self.select_camera)
        control("camera.device",self.camera_combo)
        res=NoWheelCombo()
        for value in dict.fromkeys(("640x480","1280x720","1920x1080",self.cfg["camera_resolution"])):
            res.addItem(value.replace("x"," × "),value)
        res.setCurrentIndex(res.findData(self.cfg["camera_resolution"]));res.currentIndexChanged.connect(lambda _:self.set_value("camera_resolution",res.currentData()));control("camera.resolution",res)
        self.fps = NoWheelCombo()
        for value in FPS_OPTIONS:
            self.fps.addItem(self.t("camera.rate", value=value), value)
        self.fps.setCurrentIndex(self.fps.findData(self.cfg["camera_fps"]))
        self.fps.currentIndexChanged.connect(lambda _: self.set_value("camera_fps", self.fps.currentData()))
        control("camera.fps", self.fps)
        for field,key in (("mirror_camera","settings.mirror"),("swap_hand_sides","settings.swap_sides"),("night_vision","settings.night"),("face_tracking_enabled","settings.face"),
                ("face_presence_gate","settings.gate"),("hand_overlay_enabled","settings.overlay"),("virtual_camera_enabled","virtual.enabled")):
            check=QCheckBox();self.bind(check.setText,key);check.setChecked(self.cfg[field]);check.toggled.connect(lambda v,f=field:self.set_value(f,v));box.addWidget(check)
            if field=="swap_hand_sides":self.bind(check.setToolTip,"settings.swap_tip")
        for field,key,lo,hi,scale in (("gamma","settings.gamma",50,300,100),("brightness","settings.brightness",-50,80,1),
                ("contrast","settings.contrast",50,300,100),("image_quality","settings.sharpness",0,100,1)):
            box.addWidget(self.label(key));row=QHBoxLayout();slider=NoWheelSlider(Qt.Orientation.Horizontal);slider.setRange(lo,hi);slider.setValue(round(self.cfg[field]*scale))
            val=QLabel(str(slider.value()/scale));row.addWidget(slider,1);row.addWidget(val);box.addLayout(row)
            slider.valueChanged.connect(lambda v,f=field,s=scale,l=val:(l.setText(f"{v/s:g}"),self.set_value(f,int(v) if s==1 else v/s)))
        buttons = QHBoxLayout()
        buttons.addWidget(self.button("settings.copy", self.copy_config))
        buttons.addWidget(self.button("settings.paste", self.paste_config))
        box.addLayout(buttons)
        layout.addStretch()
        return page

    def bindings_page(self):
        page,layout=self.scroll()
        layout.addWidget(self.label("bindings.intro",True))
        for hand in HANDS:
            box=self.panel("hand."+hand,layout);grid=QGridLayout();box.addLayout(grid)
            for column,key in enumerate(("bindings.gesture","bindings.action","bindings.target","bindings.hold")):grid.addWidget(self.label(key, column==2),0,column)
            grid.setColumnStretch(2,1)
            for row,gesture in enumerate(GESTURES,1):
                grid.addWidget(self.label("gesture."+gesture,True),row,0)
                key=hand+":"+gesture;self.rows[key]=BindingRow(self,key,self.cfg["bindings"][key],grid,row)
        self.binding_save_label=QLabel();layout.addWidget(self.binding_save_label);layout.addStretch();return page

    def scripts_page(self):
        page=QWidget();layout=QVBoxLayout(page);box=self.panel("scripts.title",layout)
        box.addWidget(self.label("scripts.intro",True));self.script_list=ScriptList(self.add_scripts);HiddenScrollbars(self.script_list);self.bind(self.script_list.setToolTip,"scripts.drop")
        self.script_list.setMinimumHeight(160);box.addWidget(self.script_list,1)
        row=QHBoxLayout()
        for key,fn in (("scripts.add",self.add_dialog),("scripts.run",self.run_script),("scripts.remove",self.remove_script)):row.addWidget(self.button(key,fn))
        box.addLayout(row);box.addWidget(self.label("scripts.note",True));self.refresh_scripts();return page

    def tray_setup(self):
        self.tray=QSystemTrayIcon(self);self.tray.setIcon(self.windowIcon())
        self.bind(self.tray.setToolTip,"app.title");self.tray_menu=QMenu(self)
        for key,fn in (("tray.open",self.restore_window),("tray.hide",self.hide),("tray.stop",self.controller.stop),("tray.exit",self.request_quit)):
            action=QAction(self);self.bind(action.setText,key);action.triggered.connect(fn);self.tray_menu.addAction(action)
        self.tray.setContextMenu(self.tray_menu);self.tray.activated.connect(lambda why:self.restore_window() if why in (QSystemTrayIcon.ActivationReason.Trigger,QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        if QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        else:QTimer.singleShot(0,lambda:self.notify("tray.unavailable"))

    def apply_language(self):
        application=QApplication.instance()
        if self._qt_translator is not None:
            application.removeTranslator(self._qt_translator)
            self._qt_translator.deleteLater()
        self._qt_translator=QTranslator(self)
        if self.lang!="en":
            location=QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
            catalog="pt_BR" if self.lang=="pt" else self.lang
            if self._qt_translator.load("qtbase_"+catalog,location):application.installTranslator(self._qt_translator)
        self.setWindowTitle(f'{self.t("app.title")} {__version__}')
        for setter,key in self.static:setter(self.t(key))
        for index in range(self.theme_combo.count()):
            self.theme_combo.setItemText(index, self.t("settings."+self.theme_combo.itemData(index)))
        for index, value in enumerate(FPS_OPTIONS):
            self.fps.setItemText(index, self.t("camera.rate", value=value))
        metrics = self.command_status.fontMetrics()
        flags = Qt.TextFlag.TextWordWrap
        bounds = QRect(0, 0, CONTROL_WIDTH, 0)
        self.command_status.setMinimumHeight(max(
            metrics.boundingRect(bounds, flags, self.t("recognition." + key)).height()
            for key in ("sync", "ready", "neutral", "paused")))
        self.refresh_cameras()
        for row in self.rows.values():row.translate();row.check()
        self.render_snapshot(self.controller.snapshot(),force=True)

    def set_language(self,value):
        with QSignalBlocker(self.language_combo):
            self.language_combo.setCurrentIndex(self.language_combo.findData(value))
        self.lang=value;self.cfg["language"]=value;self.apply_language();self.changed()

    def set_value(self,key,value):
        self.cfg[key]=value;self.changed()

    def changed(self):
        if self._building or self._quitting:return
        self._dirty=True;self._save_status="settings.saving";self.save_timer.start();self.update_controller()
        self.binding_save_label.setText(self.t(self._save_status))

    def save(self):
        try:
            self.store.save(self.cfg);self._dirty=False;self._save_status="settings.saved";return True
        except Exception:
            log.exception("Configuration save failed");self._save_status="settings.unsaved";self.notify("settings.unsaved");return False
        finally:
            self.binding_save_label.setText(self.t(self._save_status))

    def update_controller(self):
        self.controller.update(normalize(self.cfg),preview=self.isVisible())

    def page_changed(self, index):
        if not 0 <= index < self.pages.count() or index == self.pages.currentIndex():
            return
        # Hide and cancel the outgoing tab before showing the next one.
        self.pages.setUpdatesEnabled(False)
        try:
            self.pages.currentWidget().hide()
            self.pages.setCurrentIndex(index)
            if not self._building and self.isVisible():
                self.pages.currentWidget().enter()
        finally:
            self.pages.setUpdatesEnabled(True)
        if index == 1 and not self._building:
            self.scan_cameras()

    def toggle_camera(self):
        state=self.controller.snapshot().state
        if state in (State.STOPPED,State.ERROR):
            self.update_controller();self.controller.start()
        else:self.controller.stop()

    def poll(self):
        if not self.scan_results.empty() and not self._quitting:
            devices = self.scan_results.get()
            self.scan_pending = False
            if devices is None or devices != self.devices:
                self.devices = devices
                self.refresh_cameras()
        snap=self.controller.snapshot()
        if self.isVisible() or self._quitting:self.render_snapshot(snap)
        if self._quitting:
            if self.controller.is_closed():
                self.tray.hide();QApplication.quit()
            elif time.monotonic()-self._quit_started>5:
                self.status.setText(self.t("error.shutdown_wait"));self.force_button.show()

    def recognition_names(self, kind, keys, separator=" / "):
        # Wrap between gesture or hand names, keeping each translated phrase together.
        return separator.join(self.t(kind + "." + key).replace(" ", "\u00a0") for key in keys)

    def render_snapshot(self,snap,force=False):
        self.status.setText(self.t("state."+snap.state.value))
        colors = COLORS[self.cfg["theme"]]
        color = colors["good" if snap.state == State.RUNNING else "error" if snap.state == State.ERROR else "muted"]
        if self._status_color != color:
            self.status.setStyleSheet(f"font-weight:700;color:{color}")
            self._status_color = color
        self.start_button.setText(self.t("camera.start" if snap.state in (State.STOPPED,State.ERROR) else "camera.stop"))
        starting = snap.state in (State.STOPPED, State.ERROR)
        available = any(d.uid == self.cfg["camera_id"] for d in self.devices or ())
        self.start_button.setEnabled(not self._quitting and snap.state != State.STOPPING and (not starting or available))
        self.command_status.setVisible(snap.state == State.RUNNING)
        self.command_status.setText(self.t(snap.commands))
        if len(snap.participants)>1:
            def per_person(kind):
                lines=[]
                for uid, gestures in sorted(snap.participants.items()):
                    keys=gestures.values() if kind=="gesture" else gestures.keys()
                    names=self.recognition_names(kind, keys)
                    lines.append(f'{uid} · {names or self.t("common.none")}')
                return "\n".join(lines)
            self.values["recognition.gesture"].setText(per_person("gesture"))
            self.values["recognition.hand"].setText(per_person("hand"))
        else:
            self.values["recognition.gesture"].setText(self.recognition_names("gesture", snap.detected.values()) or self.t("common.none"))
            self.values["recognition.hand"].setText(self.recognition_names("hand", snap.detected, " · ") or self.t("common.none"))
        tracking=self.t(snap.tracking,count=snap.hands)
        if snap.faces:tracking+=" · "+self.t("recognition.face_count",count=snap.faces)
        if snap.state!=State.RUNNING or snap.message!="camera.running":tracking=self.t(snap.message,**snap.message_args)
        self.values["recognition.tracking"].setText(tracking)
        if snap.action:
            key,args=snap.action;args=dict(args)
            if "binding" in args:
                parts = translate_binding(self.lang, args["binding"]).split(" · ")
                args["binding"] = " · ".join(part.replace(" ", "\u00a0") for part in parts)
            self.values["recognition.last"].setText(self.t(key,**args))
        else:self.values["recognition.last"].setText(self.t("recognition.none"))
        self.binding_save_label.setText(self.t(self._save_status))
        if snap.frame is None:
            self._last_pixmap=None
            if starting and not available:
                self.preview.setText(self.camera_combo.currentText())
            else:
                self.preview.setText(self.t("camera.idle" if snap.state==State.STOPPED else snap.message,**snap.message_args))
            self._last_frame_id=snap.frame_id
        elif self.isVisible() and (force or snap.frame_id!=self._last_frame_id):
            frame=snap.frame;h,w=frame.shape[:2]
            image=QImage(frame.data,w,h,int(frame.strides[0]),QImage.Format.Format_RGB888)
            self._last_pixmap=QPixmap.fromImage(image)
            self.rescale();self._last_frame_id=snap.frame_id

    def rescale(self):
        if self._last_pixmap is not None:
            self.preview.setPixmap(self._last_pixmap.scaled(self.preview.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation))
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:
            if obj is self.nav_slot:
                # Slide the menu in from the left without compressing its labels.
                self.navbox.setGeometry(obj.width() - NAV_WIDTH, 0, NAV_WIDTH, obj.height())
            elif obj is self.preview:
                self.rescale()
        return super().eventFilter(obj, event)

    def showEvent(self,event):
        super().showEvent(event)
        if not self._building:self.update_controller()
    def hideEvent(self,event):
        super().hideEvent(event)
        if not self._building:self.update_controller()

    def restore_window(self):self.showNormal();self.raise_();self.activateWindow()

    def notify(self,key,**args):
        msg=QMessageBox(self);msg.setTextFormat(Qt.TextFormat.PlainText);msg.setWindowTitle(self.t("common.info"));msg.setText(self.t(key,**args));msg.addButton(self.t("common.ok"),QMessageBox.ButtonRole.AcceptRole);msg.exec()
    def ask(self,key,**args):
        msg=QMessageBox(self);msg.setTextFormat(Qt.TextFormat.PlainText);msg.setWindowTitle(self.t("common.warning"));msg.setText(self.t(key,**args));yes=msg.addButton(self.t("common.yes"),QMessageBox.ButtonRole.YesRole)
        no=msg.addButton(self.t("common.no"),QMessageBox.ButtonRole.NoRole);msg.setDefaultButton(no);msg.exec();return msg.clickedButton() is yes

    def choose_config(self, saving):
        dialog = QFileDialog(self)
        dialog.finished.connect(dialog.deleteLater)
        # Leave native dialogs enabled so Qt delegates to the Windows shell.
        dialog.setWindowTitle(self.t("settings.copy" if saving else "settings.paste"))
        dialog.setNameFilter(self.t("settings.filter"))
        dialog.setDefaultSuffix("txt")
        if saving:
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            dialog.setFileMode(QFileDialog.FileMode.AnyFile)
            dialog.selectFile("config.txt")
        else:
            dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        if not dialog.exec():
            return None
        selected = dialog.selectedFiles()
        if not selected or not selected[0]:
            return None
        path = Path(selected[0])
        if path.suffix.casefold() != ".txt":
            self.notify("settings.txt_only")
            return None
        return path

    def copy_config(self):
        path = self.choose_config(True)
        if not path:
            return
        try:
            data = self.cfg.copy()
            if os.name == "nt":
                data["windows_autostart"] = autostart_enabled()
            export_config(path, data)
        except (OSError, ValueError):
            self.notify("error.config")
            return
        self.notify("settings.copied", path=str(path))

    def paste_config(self):
        path = self.choose_config(False)
        if not path:
            return
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            self.notify("error.config")
            return
        self.import_config(text)

    def import_config(self, text):
        try:
            config = parse_export(text)
        except (ValueError, TypeError, RecursionError, OverflowError, OSError):
            self.notify("settings.invalid")
            return False
        if not self.ask("settings.confirm"):
            return False
        requested = config.pop("windows_autostart", None)
        changed = False
        if requested is not None and os.name == "nt":
            try:
                previous = autostart_enabled()
                if requested != previous:
                    if not self.ask("settings.startup_confirm", value=self.t("common.yes" if requested else "common.no")):
                        return False
                    set_autostart(requested)
                    changed = True
            except OSError:
                self.notify("error.autostart")
                return False
        try:
            self.store.save(config)
        except (OSError, ValueError):
            if changed:
                try:
                    set_autostart(previous)
                except OSError:
                    self.notify("error.autostart")
            self.notify("error.config")
            return False
        self.save_timer.stop()
        self.cfg = config
        self.lang = config["language"]
        self._dirty = False
        self._save_status = "settings.saved"
        self.build_config_pages()
        self.apply_theme()
        self.apply_language()
        self.update_controller()
        self.notify("settings.imported")
        return True

    def change_autostart(self,widget,checked):
        try:set_autostart(checked)
        except Exception:
            log.exception("Autostart setting failed");widget.blockSignals(True);widget.setChecked(not checked);widget.blockSignals(False);self.notify("error.autostart")

    def add_dialog(self):
        dialog=QFileDialog(self);dialog.setWindowTitle(self.t("scripts.add"));dialog.setOption(QFileDialog.Option.DontUseNativeDialog,True)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles);dialog.setNameFilter(self.t("scripts.filter"))
        for label,key in ((QFileDialog.DialogLabel.LookIn,"dialog.location"),(QFileDialog.DialogLabel.FileName,"dialog.filename"),
                         (QFileDialog.DialogLabel.FileType,"dialog.filetype"),(QFileDialog.DialogLabel.Accept,"dialog.open"),(QFileDialog.DialogLabel.Reject,"common.cancel")):
            dialog.setLabelText(label,self.t(key))
        if dialog.exec():self.add_scripts(dialog.selectedFiles())

    def add_scripts(self,paths):
        accepted=[];rejected=[];seen={s["path"].replace("\\","/").casefold() for s in self.cfg["scripts"]}
        for value in paths:
            p=Path(value)
            if not p.is_file() or p.suffix.lower() not in SCRIPT_EXTENSIONS:rejected.append(p.name);continue
            p=p.resolve();identity=str(p).replace("\\","/").casefold()
            if identity not in seen:
                accepted.append({"name":p.stem,"path":str(p)});seen.add(identity)
        if accepted and self.ask("scripts.trust"):
            self.cfg["scripts"].extend(accepted);self.refresh_scripts();self.changed()
        if rejected:self.notify("scripts.rejected",files=", ".join(rejected))

    def refresh_scripts(self):
        self.script_list.clear()
        for script in self.cfg["scripts"]:
            item=QListWidgetItem(script["name"]+" · "+script["path"]);self.script_list.addItem(item)
        for row in self.rows.values():row.refresh_scripts()

    def remove_script(self):
        index=self.script_list.currentRow()
        if index<0:self.notify("scripts.select");return
        if not self.ask("scripts.remove_confirm"):return
        entry=self.cfg["scripts"].pop(index)
        names={entry["path"].casefold(),entry["name"].casefold(),Path(entry["path"]).name.casefold()}
        for key,row in self.rows.items():
            if row.action.currentData()=="script" and row.target.casefold() in names:
                row.clear_target()
        self.refresh_scripts();self.changed()

    def run_script(self):
        index=self.script_list.currentRow()
        if index<0:self.notify("scripts.select");return
        if self.ask("scripts.run_confirm") and not self.controller.manual_script(self.cfg["scripts"][index]["path"]):self.notify("error.queue")

    def request_quit(self):
        if self._quitting:return
        self.save_timer.stop()
        if not self.save() and not self.ask("error.quit_save"):return
        self.device_timer.stop()
        self._quitting=True;self._quit_started=time.monotonic();self.pages.setEnabled(False);self.nav.setEnabled(False);self.show()
        self.update_controller();self.controller.close()

    def force_quit(self):
        if self._quitting and self.ask("shutdown.force_confirm"):
            log.error("User requested forced exit after blocked native driver")
            logging.shutdown();os._exit(3)

    def closeEvent(self,event):
        if self._quitting and self.controller.is_closed():
            event.accept();return
        event.ignore()
        if self._quitting:return
        if QSystemTrayIcon.isSystemTrayAvailable():self.hide()
        else:self.request_quit()
