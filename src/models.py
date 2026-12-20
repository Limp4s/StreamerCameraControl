"""Exact model integrity and recoverable atomic downloads."""
from __future__ import annotations
import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path
from .paths import MODELS

MANIFEST={
 "pose_landmarker_lite.task":("59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a","https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task"),
 "hand_landmarker.task":("fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1","https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"),
 "face_detector.tflite":("b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f","https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite"),
}
class ModelError(RuntimeError):pass
class Cancelled(RuntimeError):pass

def digest(data):
    return hashlib.sha256(data).hexdigest()

def verified_model(name, folder=MODELS, download=True, cancelled=lambda:False):
    expected,url=MANIFEST[name]
    folder=Path(folder); path=folder/name
    try:
        data=path.read_bytes()
        if digest(data)==expected:
            return data
    except OSError:
        pass
    if not download:
        raise ModelError(name)
    if cancelled():raise Cancelled()
    folder.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=name+".",suffix=".download",dir=folder)
    try:
        with os.fdopen(fd,"wb") as file, urllib.request.urlopen(url,timeout=10) as response:
            received=0
            while True:
                if cancelled():raise Cancelled()
                chunk=response.read(65536)
                if not chunk:break
                received+=len(chunk)
                if received>20*1024*1024:raise ModelError(name)
                file.write(chunk)
            file.flush();os.fsync(file.fileno())
        data=Path(tmp).read_bytes()
        if digest(data)!=expected:raise ModelError(name)
        if cancelled():raise Cancelled()
        os.replace(tmp,path)
        return data
    except Cancelled:raise
    except Exception as e:raise ModelError(name) from e
    finally:
        try:os.unlink(tmp)
        except FileNotFoundError:pass

def verify_all(folder=MODELS):
    return {name:bool(verified_model(name,folder,download=False)) for name in MANIFEST}
