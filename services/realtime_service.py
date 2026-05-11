import json
import queue
import threading
from datetime import datetime


class EventBroker:
    def __init__(self):
        self._channels = {
            "attendance_records": [],
            "face_recognition": [],
            "live_monitoring": [],
            "lecturer_attendance": [],   # channel untuk sistem attendance dosen CCTV
        }
        self._lock = threading.Lock()

    def subscribe(self, channel):
        subscriber = queue.Queue()
        with self._lock:
            self._channels.setdefault(channel, []).append(subscriber)
        return subscriber

    def unsubscribe(self, channel, subscriber):
        with self._lock:
            subscribers = self._channels.get(channel, [])
            if subscriber in subscribers:
                subscribers.remove(subscriber)

    def publish(self, channel, payload):
        event = {
            "channel": channel,
            "timestamp": datetime.utcnow().isoformat(),
            "payload": payload,
        }
        with self._lock:
            subscribers = list(self._channels.get(channel, []))
        for subscriber in subscribers:
            subscriber.put(event)


event_broker = EventBroker()


def sse_message(event_name, payload):
    return f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"
