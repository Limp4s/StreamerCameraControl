"""Small Windows integration layer."""
import os
import subprocess
import sys
from pathlib import Path
from .paths import ROOT

RUN_KEY=r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME="GestureControl"

def autostart_enabled():
    if os.name!="nt":return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as key:
            winreg.QueryValueEx(key,RUN_NAME)
        return True
    except FileNotFoundError:return False

def set_autostart(enabled):
    if os.name!="nt":raise OSError("Windows required")
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_SET_VALUE) as key:
        if enabled:
            exe=Path(sys.executable).with_name("pythonw.exe")
            if not exe.exists():exe=Path(sys.executable)
            command=subprocess.list2cmdline([str(exe),str(ROOT/"main.py")])
            winreg.SetValueEx(key,RUN_NAME,0,winreg.REG_SZ,command)
        else:
            try:winreg.DeleteValue(key,RUN_NAME)
            except FileNotFoundError:pass

