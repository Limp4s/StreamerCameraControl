"""Action execution, one bounded worker and a Windows Unicode input backend."""
from __future__ import annotations
import ctypes
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
from .config import SCRIPT_EXTENSIONS

# Stable vocabulary shared by capture, validation and Win32 output.
VK = {
    "shift":0x10,"lshift":0xA0,"rshift":0xA1,"ctrl":0x11,"lctrl":0xA2,"rctrl":0xA3,
    "alt":0x12,"lalt":0xA4,"ralt":0xA5,"win":0x5B,"lwin":0x5B,"rwin":0x5C,
    "enter":0x0D,"num_enter":0x0D,"tab":0x09,"space":0x20,"esc":0x1B,
    "backspace":0x08,"delete":0x2E,"insert":0x2D,"home":0x24,"end":0x23,
    "pageup":0x21,"pagedown":0x22,"up":0x26,"down":0x28,"left":0x25,"right":0x27,
    "capslock":0x14,"numlock":0x90,"scrolllock":0x91,"printscreen":0x2C,"pause":0x13,
    "num_add":0x6B,"num_subtract":0x6D,"num_multiply":0x6A,"num_divide":0x6F,"num_decimal":0x6E,
    ";":0xBA,"=":0xBB,"plus":0xBB,",":0xBC,"-":0xBD,".":0xBE,"/":0xBF,
    "`":0xC0,"[":0xDB,"\\":0xDC,"]":0xDD,"'":0xDE,
}
VK.update({str(i):0x30+i for i in range(10)})
VK.update({f"num{i}":0x60+i for i in range(10)})
VK.update({chr(97+i):0x41+i for i in range(26)})
VK.update({f"f{i}":0x70+i-1 for i in range(1,25)})
MODIFIERS = ("lctrl","rctrl","ctrl","lalt","ralt","alt","lshift","rshift","shift","lwin","rwin","win")
ALIASES={"escape":"esc","return":"enter","pgup":"pageup","pgdown":"pagedown","del":"delete","ins":"insert",
         "control":"ctrl","meta":"win","print":"printscreen","prtsc":"printscreen","+":"plus"}
class ActionError(Exception):
    def __init__(self,key,detail=""):
        self.key=key; self.detail=detail
        super().__init__(detail or key)

def parse_keys(value):
    if not isinstance(value,str):
        raise ActionError("error.key")
    value=value.strip().lower()
    if value=="+":
        values=["plus"]
    elif value.endswith("++"):
        values=value[:-2].split("+")+["plus"]
    else:
        values=value.split("+")
    keys=[ALIASES.get(k.strip(),k.strip()) for k in values if k.strip()]
    if not keys or len(keys)>3 or any(k not in VK for k in keys):
        raise ActionError("error.key", value)
    return tuple(dict.fromkeys(keys))

def serialize_keys(keys):
    return "+".join("plus" if k=="+" else k for k in keys)

def key_order(keys):
    return tuple(sorted(dict.fromkeys(keys), key=lambda k:MODIFIERS.index(k) if k in MODIFIERS else 99))

def unicode_units(text):
    raw=text.encode("utf-16-le")
    return [int.from_bytes(raw[i:i+2],"little") for i in range(0,len(raw),2)]

def normalized_url(value):
    val=value.strip()
    if not val.lower().startswith(("http://","https://","mailto:")):
        val="https://"+val
    try:parsed=urlsplit(val)
    except ValueError as e:raise ActionError("error.url") from e
    if parsed.scheme not in ("http","https","mailto") or (parsed.scheme!="mailto" and not parsed.hostname) or (parsed.scheme=="mailto" and not parsed.path):
        raise ActionError("error.url")
    if any(ord(c)<32 for c in val):
        raise ActionError("error.url")
    return val

def registered_script(target, scripts):
    target=target.strip()
    # Restrict execution to scripts deliberately registered by the user.
    for item in scripts:
        path=Path(item["path"])
        if target.casefold() in (str(path).casefold(),item["name"].casefold(),path.name.casefold()) or target.replace("\\","/").casefold()==str(path).replace("\\","/").casefold():
            if path.suffix.lower() not in SCRIPT_EXTENSIONS or not path.is_file():
                raise ActionError("error.script_missing", str(path))
            return path.resolve()
    raise ActionError("error.script_unregistered",target)

def valid_bindings(bindings,scripts):
    """Validate action semantics once per command revision, not on every frame."""
    valid={}
    for key,binding in bindings.items():
        try:
            action=binding["action"];target=binding["target"]
            if not target.strip():continue
            if action=="key":parse_keys(target)
            elif action=="url":normalized_url(target)
            elif action=="script":registered_script(target,scripts)
            elif action!="text":continue
            valid[key]=binding
        except (ActionError, OSError, ValueError, TypeError, KeyError):
            continue
    return valid

class WindowsInput:
    def __init__(self):
        if os.name!="nt":
            raise ActionError("error.windows")
        from ctypes import wintypes
        # The union must have the complete native INPUT size (mouse/keyboard/hardware).
        ULONG_PTR=ctypes.c_size_t
        class KEYBDINPUT(ctypes.Structure):
            _fields_=[("wVk",wintypes.WORD),("wScan",wintypes.WORD),("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ULONG_PTR)]
        class MOUSEINPUT(ctypes.Structure):
            _fields_=[("dx",wintypes.LONG),("dy",wintypes.LONG),("mouseData",wintypes.DWORD),("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ULONG_PTR)]
        class HARDWAREINPUT(ctypes.Structure):
            _fields_=[("uMsg",wintypes.DWORD),("wParamL",wintypes.WORD),("wParamH",wintypes.WORD)]
        class UNION(ctypes.Union):
            _fields_=[("ki",KEYBDINPUT),("mi",MOUSEINPUT),("hi",HARDWAREINPUT)]
        class INPUT(ctypes.Structure):
            _anonymous_=("u",)
            _fields_=[("type",wintypes.DWORD),("u",UNION)]
        self.KI,self.INPUT=KEYBDINPUT,INPUT
        self.user=ctypes.WinDLL("user32",use_last_error=True)
        self.user.SendInput.argtypes=[wintypes.UINT,ctypes.POINTER(INPUT),ctypes.c_int]
        self.user.SendInput.restype=wintypes.UINT
        self.user.MapVirtualKeyW.argtypes=[wintypes.UINT,wintypes.UINT]
        self.user.MapVirtualKeyW.restype=wintypes.UINT
        self.user.GetForegroundWindow.restype=wintypes.HWND
        self.user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
        self.user.GetWindowThreadProcessId.restype=wintypes.DWORD
        self.user.GetKeyboardLayout.argtypes=[wintypes.DWORD];self.user.GetKeyboardLayout.restype=ctypes.c_void_p
        self.user.VkKeyScanExW.argtypes=[wintypes.WCHAR,ctypes.c_void_p];self.user.VkKeyScanExW.restype=ctypes.c_short

    def _send(self,vk,scan,flags):
        event=self.INPUT(type=1)
        event.ki=self.KI(vk,scan,flags,0,0)
        if self.user.SendInput(1,ctypes.byref(event),ctypes.sizeof(event))!=1:
            raise ActionError("error.input",str(ctypes.get_last_error()))

    def foreground(self):
        return self.user.GetForegroundWindow()

    def hotkey(self,keys,cancel):
        keys=list(key_order(keys))
        foreground=self.foreground()
        if not foreground:raise ActionError("error.input")
        plus_vk=VK["plus"]
        if "plus" in keys:
            thread=self.user.GetWindowThreadProcessId(foreground,None)
            mapped=self.user.VkKeyScanExW("+",self.user.GetKeyboardLayout(thread))
            if mapped==-1:raise ActionError("error.key","+")
            plus_vk=mapped&0xff
            for flag,group in ((1,("shift","lshift","rshift")),(2,("ctrl","lctrl","rctrl")),(4,("alt","lalt","ralt"))):
                if (mapped>>8)&flag and not any(k in keys for k in group):keys.insert(0,group[0])
        pressed=[]
        try:
            for k in keys:
                if cancel() or self.foreground()!=foreground:
                    return False
                vk=plus_vk if k=="plus" else VK[k]
                scan=self.user.MapVirtualKeyW(vk,4)
                flags=1 if (scan&0xff00)==0xe000 or k=="num_enter" else 0
                self._send(vk,scan&0xff,flags)
                pressed.append((vk,scan&0xff,flags))
            time.sleep(.025)
            return True
        finally:
            # Release every key independently even when one release fails.
            errors=[]
            for vk,scan,flags in reversed(pressed):
                try:self._send(vk,scan,flags|2)
                except Exception as e:errors.append(e)
            if errors:raise errors[0]

    def text(self,text,cancel):
        foreground=self.foreground()
        if not foreground:raise ActionError("error.input")
        for char in text:
            if cancel() or self.foreground()!=foreground:return False
            for unit in unicode_units(char):
                self._send(0,unit,4)
                self._send(0,unit,4|2)
        return True

def execute(binding,scripts,cancel=lambda:False, input_factory=WindowsInput):
    action=binding["action"]; target=binding["target"]
    if cancel():return False
    if action=="key":
        return input_factory().hotkey(parse_keys(target),cancel)
    if action=="text":
        return input_factory().text(target,cancel)
    if action=="url":
        url=normalized_url(target)
        if cancel():return False
        if os.name!="nt": raise ActionError("error.windows")
        os.startfile(url)
    elif action=="script":
        path=registered_script(target,scripts)
        if cancel():return False
        if os.name!="nt":raise ActionError("error.windows")
        # ShellExecute handles associated AHK and batch files without composing a cmd string.
        # EXE is passed as a literal executable, not as shell source.
        if path.suffix.lower()==".exe":
            subprocess.Popen([str(path)],cwd=str(path.parent),shell=False)
        else:
            os.startfile(str(path),cwd=str(path.parent))
    else:
        raise ActionError("error.action")
    return True

class ActionWorker:
    def __init__(self, report, executor=execute):
        self.report=report
        self.executor=executor
        self.queue=queue.Queue(maxsize=8)
        self.lock=threading.Lock()
        self.generation=0
        self.closed=False
        self.thread=threading.Thread(target=self._run,name="SCC-Actions",daemon=True)
        self.thread.start()

    def cancel(self):
        with self.lock:
            self.generation+=1
            while True:
                try:self.queue.get_nowait();self.queue.task_done()
                except queue.Empty:break

    def submit(self,key,binding,scripts):
        with self.lock:
            if self.closed:return False
            try:self.queue.put_nowait((self.generation,key,dict(binding),list(scripts)));return True
            except queue.Full:return False

    def _run(self):
        while True:
            try: item=self.queue.get(timeout=.1)
            except queue.Empty:
                if self.closed:return
                continue
            gen,key,binding,scripts=item
            def cancelled():
                with self.lock:return self.closed or gen!=self.generation
            try:
                if not cancelled() and self.executor(binding,scripts,cancelled) and not cancelled():
                    self.report("action.done",{"binding":key})
            except ActionError as e:
                if not cancelled(): self.report(e.key,{"detail":e.detail})
            except Exception as e:
                if not cancelled(): self.report("error.action_detail",{"detail":str(e)})
            finally:
                self.queue.task_done()

    def close(self):
        self.cancel()
        with self.lock:self.closed=True
