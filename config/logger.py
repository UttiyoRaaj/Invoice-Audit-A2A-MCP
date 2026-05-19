import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler


def get_logger(name: str, log_type: str = "app") -> logging.Logger:

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger

    # =========================
    # LOG DIR
    # =========================
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)

    # =========================
    # UNIQUE FILE PER RUN
    # =========================
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"invoice_auditor_{log_type}_{timestamp}.log")

    # =========================
    # FORMAT
    # =========================
    formatter = logging.Formatter(
        "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
    )

    # =========================
    # ROTATING HANDLER
    # =========================
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=2
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # =========================
    # CONSOLE HANDLER
    # =========================
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.propagate = False

    logger.info(f"{name} logger initialized | file={log_file}")

    return logger