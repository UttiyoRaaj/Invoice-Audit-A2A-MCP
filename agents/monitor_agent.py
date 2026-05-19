from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from pathlib import Path
import time
import logging
import os

logger = logging.getLogger("MonitorAgent")

SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".docx"}


def wait_until_ready(file_path):
    size1 = -1
    while True:
        try:
            size2 = os.path.getsize(file_path)
            if size2 == size1:
                return
            size1 = size2
            time.sleep(0.5)
        except OSError:
            time.sleep(0.5)


def load_metadata(file_path: Path):
    meta_file = file_path.with_suffix(".meta.json")

    if not meta_file.exists():
        return {}

    try:
        import json
        with open(meta_file, "r") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Metadata read failed: {e}")
        return {}


class InvoiceHandler(FileSystemEventHandler):

    def __init__(self, process_callback):
        self.process_callback = process_callback

    def on_created(self, event):
        if event.is_directory:
            return

        file_path = Path(event.src_path)

        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return

        logger.info(f"📥 Detected: {file_path.name}")

        # Wait until file fully written
        wait_until_ready(file_path)

        # Process file
        self.process_callback(file_path)


class MonitorAgent:

    def __init__(self, incoming_dir, process_callback):
        self.incoming_dir = incoming_dir
        self.process_callback = process_callback
        self.observer = Observer()

    def start(self):
        handler = InvoiceHandler(self.process_callback)

        self.observer.schedule(
            handler,
            str(self.incoming_dir),
            recursive=False
        )

        self.observer.start()
        logger.info("👀 Monitoring started (Watchdog)...")

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.observer.stop()

        self.observer.join()
