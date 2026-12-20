"""Enumerate hardware video inputs without opening their capture streams."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import sys


@dataclass(frozen=True)
class PhysicalCamera:
    uid: str
    name: str
    sources: tuple[tuple[int, int], ...]


# Require a hardware bus in the Windows device interface path. Software
# filters often expose no path at all, or a ROOT / SWD device instead.
_HARDWARE = re.compile(r"(?:^|[\\/])((?:usb|pci|acpi|i2c|mipi|1394|avc)#.+?)(?:#\{|$)", re.I)
_VIRTUAL = re.compile(
    r"virtual|\bobs\b|unity[ _-]?capture|streamer camera control|manycam|snap camera|"
    r"nvidia broadcast|xsplit|droidcam|epoccam|iriun|mmhmm|\bvcam\b|splitcam|youcam|ndi video",
    re.I,
)


def collect_devices(backends, enumerate_backend):
    found = {}
    for backend in backends:
        try:
            entries = enumerate_backend(backend)
        except (OSError, RuntimeError, NotImplementedError):
            continue
        for item in entries:
            name = (item.name or "").strip()
            path = (item.path or "").casefold()
            match = _HARDWARE.search(path)
            if not match or _VIRTUAL.search(name) or _VIRTUAL.search(path):
                continue
            # The DirectShow and Media Foundation interface GUIDs can differ.
            # Store a digest so exported settings do not expose serial numbers.
            uid = hashlib.sha256(match[1].encode("utf-8")).hexdigest()
            previous = found.get(uid, PhysicalCamera(uid, "", ()))
            source = (backend, item.index)
            found[uid] = PhysicalCamera(uid, previous.name or name, previous.sources + (source,))
    return tuple(found.values())


def discover():
    if sys.platform != "win32":
        return ()
    import cv2
    from cv2_enumerate_cameras import enumerate_cameras
    return collect_devices((cv2.CAP_DSHOW, cv2.CAP_MSMF), enumerate_cameras)


def camera_sources(uid):
    """Resolve the selected device again after every unplug or backend reorder."""
    return next((d.sources for d in discover() if d.uid == uid), ())
