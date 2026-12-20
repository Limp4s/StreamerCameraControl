"""Installed environment and model integrity test without camera access."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import ImageFont
import cv2
from cv2_enumerate_cameras import enumerate_cameras
from PySide6.QtCore import qVersion
from src.models import verify_all
from src.config import normalize
from src.vision import MediaPipeProcessor
from src.paths import FONT, ICON
from PySide6.QtGui import QImage
from src.ui import MainWindow
from tools.install import t

def main():
    if QImage(str(ICON)).isNull():
        raise ValueError(t("install.invalid_icon",path=ICON))
    if "--virtual" in sys.argv:
        import pyvirtualcam
        assert pyvirtualcam.PixelFormat.RGB
    verify_all()
    processor = MediaPipeProcessor(cv2, normalize({}), lambda:False, lambda *args:None)
    try:
        analysis = processor.process(np.zeros((240,320,3),np.uint8),normalize({}))
        if not analysis.face_available or analysis.rgb is None:
            raise RuntimeError(t("error.model"))
    finally:
        processor.close()
    assert ImageFont.truetype(str(FONT),20).getbbox("Ліва рука · Mão esquerda · Čeština · Français")
    print(t("install.smoke_ok"),qVersion(),cv2.__version__,np.__version__)

if __name__=="__main__":main()
