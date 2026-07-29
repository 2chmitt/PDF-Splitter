from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import os

from pdf_splitter import __version__


def log_directory() -> Path:
    root = Path(os.getenv("LOCALAPPDATA", Path.home())) / "DivisorPDF" / "logs"
    root.mkdir(parents=True, exist_ok=True)
    return root


def configure_logging() -> Path:
    destination = log_directory() / "divisor_pdf.log"
    root = logging.getLogger()
    if not root.handlers:
        root.setLevel(logging.INFO)
        handler = RotatingFileHandler(destination, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
    logging.info("Divisor PDF %s iniciado", __version__)
    return destination
