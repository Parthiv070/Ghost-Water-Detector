import logging
import sys
from ..config import settings


_configured = False


def setup_logger(name: str = "ghost_water_detector") -> logging.Logger:
    global _configured
    if not _configured:
        level = getattr(logging, settings.log_level.upper(), logging.INFO)
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            handlers=[logging.StreamHandler(sys.stdout)],
        )
        _configured = True
    return logging.getLogger(name)


setup_logging = setup_logger


def get_logger(name: str) -> logging.Logger:
    if not _configured:
        setup_logger()
    return logging.getLogger(name)
