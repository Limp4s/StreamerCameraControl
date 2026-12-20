"""Versioned configuration, lossless legacy backup and atomic persistence."""
from __future__ import annotations
import copy
import json
import math
import os
import re
import tempfile
import threading
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = 2
LANGUAGES = ("en", "uk", "ru", "pt", "cs", "fr")
FPS_OPTIONS = (5, 10, 15, 30)
HANDS = ("LEFT", "RIGHT", "BOTH")
GESTURES = ("THUMB_UP", "PINKY", "ONE", "PEACE", "THREE", "FOUR", "OPEN_PALM", "FIST")
ACTIONS = ("none", "key", "text", "url", "script")
SCRIPT_EXTENSIONS = {".ahk", ".exe", ".bat", ".cmd"}

DEFAULT = {
    "schema_version": SCHEMA_VERSION, "camera_index": 0, "camera_resolution": "1280x720",
    "camera_fps": 30, "gesture_hold_seconds": 0.35, "cooldown_seconds": 1.2,
    "night_vision": False, "gamma": 1.5, "brightness": 12, "contrast": 1.25,
    "image_quality": 50, "mirror_camera": True, "swap_hand_sides": False, "face_presence_gate": False,
    "face_tracking_enabled": True, "hand_overlay_enabled": True,
    "virtual_camera_enabled": True, "inference_width": 384, "hand_overlay_hold_seconds": 0.5,
    "theme": "dark", "camera_id": "", "language": "en", "bindings": {}, "scripts": [],
}
BOOLEANS = ("night_vision", "mirror_camera", "face_presence_gate", "face_tracking_enabled",
            "hand_overlay_enabled", "virtual_camera_enabled", "swap_hand_sides")
NUMBERS = {
    "camera_index": (0, 63, int), "camera_fps": (5, 60, int),
    "gesture_hold_seconds": (.05, 5., float), "cooldown_seconds": (0., 30., float),
    "gamma": (.5, 3., float), "brightness": (-50, 80, int),
    "contrast": (.5, 3., float), "image_quality": (0, 100, int),
    "inference_width": (320, 1024, int), "hand_overlay_hold_seconds": (0., 5., float),
}

def number(value, default, lo, hi, kind):
    if isinstance(value, bool):
        return default
    try:
        v = float(value)
        if not math.isfinite(v):
            return default
        return kind(max(lo, min(hi, v)))
    except (ValueError, TypeError, OverflowError):
        return default

def bool_value(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, (str, int)) and str(value).strip().lower() in ("true", "1", "false", "0"):
        return str(value).strip().lower() in ("true", "1")
    return default

def resolution(value):
    if isinstance(value, str):
        try:
            w, h = map(int, value.lower().split("x"))
            if 160 <= w <= 7680 and 120 <= h <= 4320:
                return f"{w}x{h}"
        except (ValueError, TypeError):
            pass
    return DEFAULT["camera_resolution"]

def string(value, default=""):
    return value if isinstance(value, str) else default

def _json_safe(value):
    # JSON's permissive decoder accepts NaN/Infinity; never persist them.
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k:_json_safe(v) for k,v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value

def normalize(raw):
    """Repair only invalid fields, preserve unknown extension data verbatim."""
    raw = raw if isinstance(raw, dict) else {}
    result = _json_safe(copy.deepcopy(raw))
    for k, v in DEFAULT.items():
        result.setdefault(k, copy.deepcopy(v))
    result["schema_version"] = SCHEMA_VERSION
    result.pop("gestures_enabled", None)
    if result["theme"] not in ("dark", "light"):
        result["theme"] = "dark"
    if not re.fullmatch(r"[a-f0-9]{64}", string(result["camera_id"])):
        result["camera_id"] = ""
    if "camera_resolution" not in raw and raw.get("capture_size") in ("small", "medium", "large"):
        result["camera_resolution"] = {"small":"640x480","medium":"1280x720","large":"1920x1080"}[raw["capture_size"]]
    result["camera_resolution"] = resolution(result["camera_resolution"])
    for k in BOOLEANS:
        result[k] = bool_value(result[k], DEFAULT[k])
    for k, (lo, hi, kind) in NUMBERS.items():
        result[k] = number(result[k], DEFAULT[k], lo, hi, kind)
    result["camera_fps"] = min(FPS_OPTIONS, key=lambda fps: abs(fps - result["camera_fps"]))
    if result["language"] not in LANGUAGES:
        result["language"] = "en"
    scripts = []
    seen = set()
    for entry in result["scripts"] if isinstance(result["scripts"], list) else []:
        if isinstance(entry, str):
            entry = {"path": entry}
        if not isinstance(entry, dict):
            continue
        path = string(entry.get("path")).strip()
        if not path or "\x00" in path or Path(path).suffix.lower() not in SCRIPT_EXTENSIONS:
            continue
        identity = path.replace("\\", "/").casefold()
        if identity in seen:
            continue
        seen.add(identity)
        scripts.append({**entry, "path":path, "name":string(entry.get("name")).strip() or Path(path.replace("\\", "/")).stem})
    result["scripts"] = scripts
    bindings = {}
    original = result["bindings"] if isinstance(result["bindings"], dict) else {}
    for hand in HANDS:
        for gesture in GESTURES:
            key = f"{hand}:{gesture}"
            item = original.get(key, {})
            item = item if isinstance(item, dict) else {}
            action = item.get("action")
            action = action if action in ACTIONS else "none"
            target = string(item.get("target"))
            # Structured key input is serialized in the backwards-compatible target field.
            if action == "key" and isinstance(item.get("keys"), list) and all(isinstance(k, str) for k in item["keys"]):
                target = "+".join("plus" if k == "+" else k for k in item["keys"])
            binding = {**item, "action":action, "target":target,
                       "hold_seconds":number(item.get("hold_seconds"),result["gesture_hold_seconds"],.05,5.,float)}
            binding.pop("keys", None)
            bindings[key] = binding
    # Retain unknown bindings in a separate extension so they do not execute.
    unknown = {k:v for k,v in original.items() if k not in bindings}
    if unknown:
        old = result.get("legacy_bindings")
        result["legacy_bindings"] = {**(old if isinstance(old, dict) else {}), **unknown}
    result["bindings"] = bindings
    return result

class ConfigStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.notices = []

    def _backup(self, data: bytes, reason: str) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = self.path.with_name(f"{self.path.name}.{reason}-{stamp}.bak")
        with backup.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        return backup

    def load(self):
        with self._lock:
            self.notices.clear()
            if not self.path.exists():
                return normalize({})
            data = self.path.read_bytes()
            try:
                raw = json.loads(data.decode("utf-8-sig"))
                if not isinstance(raw, dict):
                    raise ValueError("configuration root must be an object")
            except (UnicodeError, ValueError):
                self._backup(data, "corrupt")
                self.notices.append("config.recovered")
                # Recover the last independently validated saved configuration if available.
                previous = self.path.with_name(self.path.name + ".previous")
                if previous.exists():
                    try:
                        candidate = json.loads(previous.read_text(encoding="utf-8-sig"))
                        if isinstance(candidate, dict):
                            return normalize(candidate)
                    except (OSError, ValueError):
                        pass
                return normalize({})
            valid = normalize(raw)
            if raw != valid:
                self._backup(data, "migration" if raw.get("schema_version") != SCHEMA_VERSION else "repair")
                self.notices.append("config.migrated" if raw.get("schema_version") != SCHEMA_VERSION else "config.repaired")
            return valid

    @staticmethod
    def _atomic_write(path, data):
        fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(name, path)
        finally:
            try: os.unlink(name)
            except FileNotFoundError: pass

    def save(self, data):
        with self._lock:
            valid = normalize(data)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            encoded = (json.dumps(valid, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
            if self.path.exists():
                old = self.path.read_bytes()
                if old == encoded:
                    return valid
                try:
                    decoded = json.loads(old.decode("utf-8-sig"))
                    if isinstance(decoded, dict):
                        self._atomic_write(self.path.with_name(self.path.name+".previous"), old)
                except (UnicodeError, ValueError):
                    pass
            self._atomic_write(self.path, encoded)
            return valid

class InstanceLock:
    """OS-held lock, automatically released even after a crash."""
    def __init__(self, path):
        self.path = Path(path)
        self.file = None

    def acquire(self):
        self.file = self.path.open("a+b")
        try:
            self.file.seek(0, os.SEEK_END)
            if self.file.tell() == 0:
                self.file.write(b"0"); self.file.flush()
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            self.file.close(); self.file = None
            return False

    def close(self):
        if self.file is not None:
            self.file.close()
            self.file = None


def parse_export(text):
    """Validate a complete export without silently defaulting incompatible fields."""
    from .actions import valid_bindings

    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate configuration key")
        return obj

    raw = json.loads(text.lstrip("\ufeff"), object_pairs_hook=unique)
    if isinstance(raw, dict):
        # Older schema-2 exports had a manual switch and no theme or hardware identity.
        raw.pop("gestures_enabled", None)
        raw.setdefault("theme", "dark")
        raw.setdefault("camera_id", "")
    if not isinstance(raw, dict) or not DEFAULT.keys() <= raw.keys():
        raise ValueError("Incomplete configuration")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Incompatible version")
    if "windows_autostart" in raw and type(raw["windows_autostart"]) is not bool:
        raise ValueError("Invalid startup preference")
    if any(type(raw[k]) is not bool for k in BOOLEANS):
        raise ValueError("Invalid flag")
    for key, (low, high, kind) in NUMBERS.items():
        value = raw[key]
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(key)
        if kind is int and type(value) is not int:
            raise ValueError(key)
    data = normalize(raw)
    if data != raw:
        raise ValueError("Invalid settings or bindings")
    for item in data["bindings"].values():
        if type(item["hold_seconds"]) not in (int, float) or "\x00" in item["target"]:
            raise ValueError("Invalid binding")
    active = {k for k, item in data["bindings"].items()
              if item["action"] != "none" and item["target"].strip()}
    if not active <= valid_bindings(data["bindings"], data["scripts"]).keys():
        raise ValueError("Invalid command or missing script")
    return data


def export_config(path, config):
    if path.suffix.casefold() != ".txt":
        raise ValueError("Expected a text file")
    text = json.dumps(normalize(config), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    ConfigStore._atomic_write(path, text.encode("utf-8"))
    return text
