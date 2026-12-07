from __future__ import annotations

import queue
import threading
import time

from hotel_booking.notifications import Confirmation, NotificationCounts, NotificationSender

class SlowNotificationSender(NotificationSender):
    """Simulates a slow mail server."""
    def __init__(self, delay_seconds: float = 1.0) -> None:
        self.delay_seconds = delay_seconds
        self.sent = 0

    def send_confirmation(self, confirmation: Confirmation) -> None:
        time.sleep(self.delay_seconds)
        self.sent += 1

class QueuedNotificationSender(NotificationSender):
    """Puts confirmations on a bounded queue and processes them in a background thread."""
    def __init__(self, maxsize: int = 100, worker_delay: float = 0.1) -> None:
        self._queue: queue.Queue[Confirmation] = queue.Queue(maxsize=maxsize)
        self._counts = NotificationCounts()
        self._worker_delay = worker_delay
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._process_queue, daemon=True)
        self._worker.start()

    def send_confirmation(self, confirmation: Confirmation) -> None:
        try:
            self._queue.put_nowait(confirmation)
            self._counts.enqueued += 1
        except queue.Full:
            self._counts.refused += 1

    def _process_queue(self) -> None:
        while not self._stop_event.is_set() or not self._queue.empty():
            try:
                confirmation = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            
            try:
                time.sleep(self._worker_delay)
                self._counts.completed += 1
            except Exception:
                self._counts.failed += 1
            finally:
                self._queue.task_done()

    def stop_and_drain(self) -> None:
        self._stop_event.set()
        self._worker.join(timeout=5.0)

    @property
    def counts(self) -> NotificationCounts:
        return self._counts