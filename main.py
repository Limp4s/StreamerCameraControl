"""Entry point. Diagnostic logging and single-instance protection precede Qt imports."""
from __future__ import annotations
import ctypes
import json
import logging
import os
import sys
import threading
from src import __version__
from src.config import ConfigStore,InstanceLock,LANGUAGES
from src.localization import tr
from src.paths import ROOT,CONFIG,ICON
from src.logging_setup import setup_logging

def startup_language():
    try:
        lang=json.loads(CONFIG.read_text(encoding="utf-8-sig")).get("language","en")
        return lang if lang in LANGUAGES else "en"
    except Exception:return "en"

def native_message(lang,key):
    text=tr(lang,key)
    if os.name=="nt":
        ctypes.windll.user32.MessageBoxW(None,text,tr(lang,"app.title"),0x10)
    else:
        sys.stderr.write(text+"\n")

def main():
    lang=startup_language()
    lock=InstanceLock(ROOT/".instance.lock")
    logger=logging.getLogger("scc")
    acquired=False
    try:
        logger=setup_logging()
        acquired=lock.acquire()
        if not acquired:
            native_message(lang,"error.instance");return 2
        sys.excepthook=lambda typ,value,tb:logger.critical("Unhandled exception",exc_info=(typ,value,tb))
        threading.excepthook=lambda args:logger.critical("Unhandled worker exception",exc_info=(args.exc_type,args.exc_value,args.exc_traceback))
        store=ConfigStore(CONFIG);config=store.load();lang=config["language"]
        from PySide6.QtWidgets import QApplication
        from src.ui import MainWindow
        from PySide6.QtGui import QIcon
        if os.name == "nt":
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Streamer.CameraControl")
        app=QApplication(sys.argv);app.setQuitOnLastWindowClosed(False)
        app.setApplicationName("Streamer Camera Control")
        app.setApplicationVersion(__version__)
        app.setWindowIcon(QIcon(str(ICON)))
        window=MainWindow(store,config);window.show()
        return app.exec()
    except Exception:
        logger.critical("Application initialization failed",exc_info=True)
        native_message(lang,"error.startup")
        return 1
    finally:
        if acquired:lock.close()
        logging.shutdown()

if __name__=="__main__":
    sys.exit(main())
