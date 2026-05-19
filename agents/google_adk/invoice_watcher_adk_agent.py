from agents.google_adk.base import GoogleADKAgent
from agents.monitor_agent import MonitorAgent
import threading


class GoogleADKInvoiceWatcherAgent(GoogleADKAgent):
    def __init__(self):
        super().__init__(
            name="InvoiceWatcherAgent",
            description="Google ADK agent that monitors an incoming invoice directory.",
            capabilities={
                "watch_invoices": "Monitors a file system directory for incoming invoice documents"
            },
        )
        self.monitor_thread = None
        self.monitor = None

    def perform_task(self, payload: dict) -> dict:
        incoming_dir = payload.get("incoming_dir")
        callback = payload.get("callback")

        if not incoming_dir or not callback:
            return {
                "status": "failed",
                "error": "incoming_dir and callback are required"
            }

        # Start monitor in background thread
        self.monitor = MonitorAgent(
            incoming_dir=incoming_dir,
            process_callback=callback
        )

        self.monitor_thread = threading.Thread(target=self.monitor.start, daemon=True)
        self.monitor_thread.start()

        return {
            "status": "watching",
            "incoming_dir": str(incoming_dir),
            "thread_started": True
        }
