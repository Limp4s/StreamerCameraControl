"""Write crash reports lazily. Routine messages stay off disk."""
import logging
from logging.handlers import RotatingFileHandler
from .paths import LOG_DIR


def clean_legacy_logs():
    for name in ("application.log", "application.log.1", "application.log.2",
                 "application.log.3", "install.log", "driver.log"):
        try:
            (LOG_DIR / name).unlink(missing_ok=True)
        except OSError:
            pass


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    clean_legacy_logs()
    logger = logging.getLogger("scc")
    logger.setLevel(logging.CRITICAL)
    logger.propagate = False
    if not logger.handlers:
        handler = RotatingFileHandler(LOG_DIR / "crash.log", maxBytes=1_000_000,
                                      backupCount=3, encoding="utf-8", delay=True)
        handler.setLevel(logging.CRITICAL)
        handler.setFormatter(logging.Formatter("%(asctime)s %(threadName)s %(message)s"))
        logger.addHandler(handler)
    return logger
