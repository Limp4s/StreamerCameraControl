"""Per-user Windows uninstall. Only the package and its own runtime are removable."""
from __future__ import annotations
import ctypes
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import __version__
from src.config import InstanceLock
from src.platform_windows import RUN_KEY, RUN_NAME
from tools import driver
from tools.driver import t

APP = "Streamer Camera Control"
OWNER = "scc-owner = Streamer Camera Control"
PROGRAM = (
    "main.py", "INSTALL.bat", "assets/app.ico", "assets/fonts/DejaVuSans.ttf", "assets/fonts/LICENSE",
    "assets/virtual_camera/UninstallDriver.bat", "tools/smoke.py", "tools/requirements.in",
    "src/actions.py", "src/camera.py", "src/devices.py", "src/gestures.py", "src/models.py",
    "src/tracking.py", "src/ui.py", "src/vision.py", "tests/__init__.py",
    "tests/integration/__init__.py", "tests/integration/test_driver.py",
    "tests/integration/test_camera.py", "tests/integration/test_optional_runtime.py",
    "tests/unit/__init__.py", "tests/unit/test_actions.py", "tests/unit/test_config.py",
    "tests/unit/test_gestures.py", "tests/unit/test_localization_models.py",
)
# Leave these in place until other cleanup has succeeded so a failed run can be retried.
SUPPORT = ("START.vbs", "src/config.py", "src/localization.py", "src/logging_setup.py",
           "src/paths.py", "src/platform_windows.py", "src/__init__.py", "tools/driver.py",
           "tools/install.py", "UNINSTALL.bat", "tools/uninstall.py")
MODELS = ("hand_landmarker.task", "pose_landmarker_lite.task", "face_detector.tflite")


def app_key(root):
    identifier = uuid.uuid5(uuid.NAMESPACE_URL, str(root).casefold())
    return rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\StreamerCameraControl-{identifier}"


def register(root):
    import winreg
    exe = getattr(sys, "_base_executable", sys.executable)
    command = subprocess.list2cmdline([exe, "-I", "-B", str(root / "tools/uninstall.py")])
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, app_key(root), 0, winreg.KEY_SET_VALUE) as key:
        for name, value in (("DisplayName", APP), ("DisplayVersion", __version__),
                            ("DisplayIcon", str(root / "assets/app.ico")), ("InstallLocation", str(root)),
                            ("UninstallString", command)):
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for flag in ("NoModify", "NoRepair"):
            winreg.SetValueEx(key, flag, 0, winreg.REG_DWORD, 1)


def remove_registry(root):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
            command = winreg.QueryValueEx(key, RUN_NAME)[0]
            for exe in ("pythonw.exe", "python.exe"):
                expected = subprocess.list2cmdline([str(root / ".venv/Scripts" / exe), str(root / "main.py")])
                if command.casefold() == expected.casefold():
                    winreg.DeleteValue(key, RUN_NAME)
                    break
    except FileNotFoundError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, app_key(root)) as key:
            location = winreg.QueryValueEx(key, "InstallLocation")[0]
        if Path(location) == root:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, app_key(root))
    except FileNotFoundError:
        pass


def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def check_paths(root):
    # Never follow a redirected installation subdirectory into personal files.
    for name in ("src", "tools", "assets", "assets/models", "assets/fonts", "assets/virtual_camera",
                 "tests", "tests/unit", "tests/integration", "logs", ".instance.lock"):
        if linked(root / name):
            raise OSError(str(root / name))


def remove_files(root, keep, shared):
    check_paths(root)
    files = {root / name for name in PROGRAM}
    support = [root / name for name in SUPPORT]
    for _, name, digest in driver.DLLS:
        dll = root / "assets/virtual_camera" / name
        if dll.exists() and (linked(dll) or hashlib.sha256(dll.read_bytes()).hexdigest() != digest):
            shared.add(name)
        if name not in shared:
            files.add(dll)
    for name in MODELS:
        files.add(root / "assets/models" / name)
        files.update((root / "assets/models").glob(name + ".????????.download"))
    for name in ("crash.log", "application.log"):
        files.add(root / "logs" / name)
        files.update(root / "logs" / f"{name}.{n}" for n in range(1, 4))
    files.update((root / "logs/install.log", root / "logs/driver.log"))
    for name in ("config.json", "config.json.previous"):
        files.update(root.glob(name + ".????????.tmp"))
        if not keep:
            files.add(root / name)
    if not keep:
        files.update(p for p in root.glob("config.json.*.bak") if re.fullmatch(
            r"config\.json\.(corrupt|migration|repair)-\d{8}-\d{6}-\d{6}\.bak", p.name))
    for module in [*files, *support]:
        if module.suffix == ".py":
            cache = module.parent / "__pycache__"
            if not linked(cache):
                files.update(cache.glob(module.stem + ".cpython-*.pyc"))
    for env in [root / ".venv", *root.glob(".venv.backup-*")]:
        if not env.exists():
            continue
        cfg = env / "pyvenv.cfg"
        if (linked(env) or linked(cfg) or not cfg.is_file() or
                OWNER not in cfg.read_text(encoding="utf-8", errors="replace").splitlines()):
            shared.add(env.name)
            continue
        shutil.rmtree(env)
    for path in sorted(files):
        path.unlink(missing_ok=True)
    return support


def cleanup(root, keep, progress):
    check_paths(root)
    lock = InstanceLock(root / ".instance.lock")
    if not lock.acquire():
        raise RuntimeError(t("remove.busy"))
    try:
        progress(1, "remove.driver")
        if driver.main(["uninstall"]):
            raise RuntimeError(t("remove.driver"))
        shared = set()
        for _, name, _ in driver.DLLS:
            state = driver.registration_state(root / "assets/virtual_camera" / name)
            if state == "owned":
                raise RuntimeError(name)
            if state == "shared":
                shared.add(name)
        progress(2, "remove.links")
        subprocess.run(["cscript.exe", "//Nologo", str(root / "START.vbs"), "/remove-shortcuts"], check=True)
        progress(3, "remove.files")
        support = remove_files(root, keep, shared)
        remove_registry(root)
        for path in support:
            path.unlink(missing_ok=True)
    finally:
        lock.close()
    (root / ".instance.lock").unlink(missing_ok=True)
    for name in ("tests/integration", "tests/unit", "tests", "tools", "src", "assets/models",
                 "assets/fonts", "assets/virtual_camera", "assets", "logs", ""):
        folder = root / name
        cache = folder / "__pycache__"
        if not linked(cache) and cache.is_dir() and not any(cache.iterdir()):
            cache.rmdir()
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    return shared


def message(text, flags):
    return ctypes.windll.user32.MessageBoxW(None, text, f"{APP} {__version__}", flags)


def progress(step, key):
    print(f"[{step}/3] {t(key)}", flush=True)


def main():
    if os.name != "nt":
        return 1
    try:
        os.chdir(ROOT.parent)
        # A running virtual interpreter locks the very files we need to remove.
        if sys.prefix != sys.base_prefix:
            subprocess.Popen([sys._base_executable, "-I", "-B", str(Path(__file__).resolve())],
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
            return 0
        if message(t("remove.confirm") + "\n\n" + str(ROOT), 0x124) != 6:
            return 0
        answer = message(t("remove.keep"), 0x23)
        if answer not in (6, 7):
            return 0
        keep = answer == 6
        shared = cleanup(ROOT, keep, progress)
        result = t("remove.done")
        if keep:
            result += "\n" + t("remove.saved", path=ROOT)
        if shared:
            result += "\n" + t("remove.shared")
        message(result, 0x40)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        message(t("remove.failed") + "\n" + str(error), 0x10)
        return 1


if __name__ == "__main__":
    sys.exit(main())
