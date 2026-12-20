"""Windows x64 setup; source and configuration are never overwritten."""
from __future__ import annotations
import json
import os
import platform
import struct
import subprocess
import sys
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src import __version__
from src.localization import tr
from src.config import LANGUAGES
from src.logging_setup import clean_legacy_logs
try:
    LANG=json.loads((ROOT/"config.json").read_text(encoding="utf-8-sig")).get("language","en")
    if LANG not in LANGUAGES:LANG="en"
except Exception:LANG="en"
def t(key,**args):return tr(LANG,key,**args)
VENV=ROOT/".venv"
PYTHON=VENV/"Scripts"/"python.exe"


def supported():
    return sys.implementation.name=="cpython" and os.name=="nt" and sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize("P")==8 and platform.machine().lower() in ("amd64","x86_64")

def require_files(*names):
    missing = [str(ROOT/name) for name in names
               if not (ROOT/name).is_file() or not (ROOT/name).stat().st_size]
    if missing:
        raise FileNotFoundError(t("install.missing") + ":\n" + "\n".join(missing))

# This is a separate interpreter. It cannot see imports from install.py.
VENV_CHECK = """
import importlib.metadata as metadata
import struct
import sys
from pathlib import Path

if (sys.prefix == sys.base_prefix or Path(sys.prefix) != Path(sys.argv[1])
        or sys.implementation.name != 'cpython' or sys.version_info[:2] not in ((3,11),(3,12))
        or struct.calcsize('P') != 8):
    sys.exit('Incompatible Python environment')
import pip
conflicts = {'opencv-python', 'opencv-python-headless', 'opencv-contrib-python-headless'}
for dist in metadata.distributions():
    name = dist.metadata.get('Name', '').lower()
    if name in conflicts:
        sys.exit('Conflicting OpenCV package: ' + name)
"""

def reusable():
    if not PYTHON.is_file() or not PYTHON.with_name("pythonw.exe").is_file():
        return False
    try:
        call([PYTHON, "-I", "-c", VENV_CHECK, VENV])
    except (OSError, RuntimeError):
        return False
    return True

def call(args, *, quiet=False):
    result = subprocess.run([str(x) for x in args], cwd=ROOT,
                            env={**os.environ, "PYTHONUTF8": "1"},
                            stdout=subprocess.PIPE if quiet else None,
                            stderr=subprocess.STDOUT if quiet else None,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        if result.stdout:
            print(result.stdout.strip())
        raise RuntimeError(t("install.step_failed", code=result.returncode))


def main():
    if not supported():
        print(t("install.python"))
        return 1
    try:
        print("[1/4]", t("install.environment"), flush=True)
        require_files("UNINSTALL.bat", "tools/uninstall.py", "tools/requirements.in", "tools/smoke.py", "tools/driver.py",
                      "assets/virtual_camera/UnityCaptureFilter32.dll",
                      "assets/virtual_camera/UnityCaptureFilter64.dll",
                      "main.py", "START.vbs", "assets/app.ico", "assets/fonts/DejaVuSans.ttf",
                      "assets/models/pose_landmarker_lite.task", "assets/models/hand_landmarker.task", "assets/models/face_detector.tflite",
                      *(f"src/{name}.py" for name in ("actions","camera","config","devices","gestures",
                        "localization","logging_setup","models","paths","platform_windows","tracking","ui","vision")))
        from tools.uninstall import OWNER, register
        clean_legacy_logs()
        if VENV.exists() and not reusable():
            backup = ROOT / (".venv.backup-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
            print(t("install.backup", path=backup))
            VENV.rename(backup)
        if not VENV.exists():
            call([sys.executable, "-m", "venv", VENV])
            with (VENV / "pyvenv.cfg").open("a", encoding="utf-8") as cfg:
                cfg.write(f"\n{OWNER}\n")
        require_files(".venv/Scripts/python.exe", ".venv/Scripts/pythonw.exe")
        print("[2/4]", t("install.packages"), flush=True)
        # Pip retains satisfied packages and uses its download cache on repeat installs.
        call([PYTHON, "-m", "pip", "install", "--only-binary=:all:", "--disable-pip-version-check",
              "--no-input", "--quiet", "-r", ROOT/"tools"/"requirements.in"])
        call([PYTHON, "-m", "pip", "check"], quiet=True)
        print("[3/4]", t("install.check"), flush=True)
        call([PYTHON, ROOT/"tools"/"smoke.py", "--virtual"], quiet=True)
        print("[4/4]", t("install.driver"), flush=True)
        call([PYTHON, ROOT/"tools"/"driver.py", "install"])
        call(["cscript.exe", "//Nologo", ROOT/"START.vbs", "/shortcut", __version__])
        if os.name == "nt":
            register(ROOT)
        print(f"\nStreamer Camera Control {__version__}  |  {t('install.done')}")
        return 0
    except (OSError, RuntimeError) as error:
        print(t("install.failed"), error, sep="\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
