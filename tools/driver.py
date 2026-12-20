"""Manage the bundled COM filter with explicit UAC elevation and rollback."""
from __future__ import annotations
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.localization import tr
from src.config import LANGUAGES
try:
    LANG=json.loads((ROOT/"config.json").read_text(encoding="utf-8-sig")).get("language","en")
    if LANG not in LANGUAGES:LANG="en"
except Exception:LANG="en"
def t(key,**args):return tr(LANG,key,**args)
DLL_DIR=ROOT/"assets"/"virtual_camera"
DLLS=(
    ("SysWOW64","UnityCaptureFilter32.dll","aa3ebdf03dea7f3aab3dd7b724751f49ed71672256b57c6a19aa6809cabf30ba"),
    ("System32","UnityCaptureFilter64.dll","72812f5363d8ecb45632253f8c8c888844b1b62e27616f3c8cc21064ccde25e5"),
)
def files(system_root,folder=DLL_DIR,partial=False,report=print):
    result=[]
    for arch,name,digest in DLLS:
        dll=folder/name;reg=Path(system_root)/arch/"regsvr32.exe"
        try:
            if not dll.is_file() or hashlib.sha256(dll.read_bytes()).hexdigest()!=digest:
                raise RuntimeError(t("driver.invalid_file",name=name))
            if not reg.is_file():raise RuntimeError(t("driver.missing_reg",path=reg))
        except (OSError,RuntimeError) as e:
            if not partial:raise
            report(str(e));continue
        result.append((reg,dll))
    return result

def register(entries,run=subprocess.run,report=print):
    attempted=[]
    for reg,dll in entries:
        attempted.append((reg,dll))
        try:rc=run([str(reg),"/s","/i:UnityCaptureName=Streamer Camera Control",str(dll)],check=False).returncode
        except OSError as e:report(str(e));rc=1
        report(t("driver.register",name=dll.name,code=rc))
        if rc:
            # Attempt every rollback, including a partially registered failing filter.
            failed=unregister(reversed(attempted),run,report)
            if failed:report(t("driver.rollback"))
            return 2 if failed else 1
    return 0

def unregister(entries,run=subprocess.run,report=print):
    result=0
    for reg,dll in entries:
        try:rc=run([str(reg),"/s","/u",str(dll)],check=False).returncode
        except OSError as e:report(str(e));rc=1
        report(t("driver.unregister",name=dll.name,code=rc))
        if rc:result=1
    return result

def elevate(mode):
    # ShellExecuteEx requests the standard UAC dialog; no elevation bypass.
    from ctypes import wintypes
    class SHELLEXECUTEINFO(ctypes.Structure):
        _fields_=[("cbSize",wintypes.DWORD),("fMask",ctypes.c_ulong),("hwnd",wintypes.HWND),
                  ("lpVerb",wintypes.LPCWSTR),("lpFile",wintypes.LPCWSTR),("lpParameters",wintypes.LPCWSTR),
                  ("lpDirectory",wintypes.LPCWSTR),("nShow",ctypes.c_int),("hInstApp",wintypes.HINSTANCE),
                  ("lpIDList",ctypes.c_void_p),("lpClass",wintypes.LPCWSTR),("hkeyClass",wintypes.HKEY),
                  ("dwHotKey",wintypes.DWORD),("hIcon",wintypes.HANDLE),("hProcess",wintypes.HANDLE)]
    info=SHELLEXECUTEINFO()
    info.cbSize=ctypes.sizeof(info);info.fMask=0x40;info.lpVerb="runas";info.lpFile=sys.executable
    info.lpParameters=subprocess.list2cmdline(["-I","-B",str(Path(__file__).resolve()),mode,"--elevated"])
    info.lpDirectory=str(ROOT);info.nShow=1
    shell=ctypes.WinDLL("shell32",use_last_error=True);kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    shell.ShellExecuteExW.argtypes=[ctypes.POINTER(SHELLEXECUTEINFO)];shell.ShellExecuteExW.restype=wintypes.BOOL
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];kernel.WaitForSingleObject.restype=wintypes.DWORD
    kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)];kernel.GetExitCodeProcess.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
    if not shell.ShellExecuteExW(ctypes.byref(info)):
        print(t("driver.elevation",code=ctypes.get_last_error()));return 1
    try:
        if kernel.WaitForSingleObject(info.hProcess,0xffffffff)!=0:return 1
        code=wintypes.DWORD()
        return int(code.value) if kernel.GetExitCodeProcess(info.hProcess,ctypes.byref(code)) else 1
    finally:kernel.CloseHandle(info.hProcess)

def registration_state(dll):
    """Distinguish this installation's filter from another DirectShow device."""
    import winreg
    view = winreg.KEY_WOW64_32KEY if dll.name.endswith("32.dll") else winreg.KEY_WOW64_64KEY
    access = winreg.KEY_READ | view
    category = r"CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance"
    state = "absent"
    try:
        devices = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, category, 0, access)
    except FileNotFoundError:
        return state
    with devices:
        for index in range(winreg.QueryInfoKey(devices)[0]):
            try:
                with winreg.OpenKey(devices, winreg.EnumKey(devices, index), 0, access) as device:
                    clsid = winreg.QueryValueEx(device, "CLSID")[0]
                    name = winreg.QueryValueEx(device, "FriendlyName")[0]
                with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"CLSID\{clsid}\InprocServer32", 0, access) as server:
                    path = Path(os.path.expandvars(winreg.QueryValueEx(server, "")[0].strip('"')))
                if path != dll:
                    # Only inspect alternate paths to this filter, not unrelated camera servers.
                    if path.name.casefold() == dll.name.casefold() and path.samefile(dll):
                        return "shared"
                    continue
                if name != "Streamer Camera Control":
                    return "shared"
                state = "owned"
            except FileNotFoundError:
                continue
    return state


def registered(dll):
    return registration_state(dll) == "owned"


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("install","uninstall") or os.name!="nt":
        print(t("driver.usage"));return 1
    try:
        installing = argv[0] == "install"
        entries = files(os.environ["SystemRoot"], partial=not installing)
        # Recheck ownership in the elevated process before invoking regsvr32.
        entries = [(reg, dll) for reg, dll in entries if registered(dll) != installing]
        if not entries:
            if installing:
                print(t("driver.ready"))
            return 0
        if not ctypes.windll.shell32.IsUserAnAdmin():
            if "--elevated" in argv:
                return 1
            code = elevate(argv[0])
        elif installing:
            code = register(entries)
        else:
            code = unregister(entries)
        if code or any(registered(dll) != installing for _, dll in entries):
            print(t("driver.verify" if installing else "remove.failed"))
            return code or 1
        return code
    except Exception as e:
        print(t("driver.failed",detail=e));return 1

if __name__=="__main__":sys.exit(main())
