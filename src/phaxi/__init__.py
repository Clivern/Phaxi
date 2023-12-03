"""Talk to an Arduino from a Raspberry Pi over serial, one JSON message per line.

Each message is one JSON object on its own line:

    {"topic": "led", "data": {"on": true}}            event, no reply
    {"id": 7, "topic": "ping"}                         request
    {"reply_to": 7, "topic": "ping", "data": {...}}    reply
    {"reply_to": 7, "topic": "ping", "error": "..."}   failed reply

Logs go to the "phaxi" logger. Every message sent and received is logged at
DEBUG; problems are logged at WARNING or ERROR.
"""

import itertools
import json
import logging
import queue
import threading

import serial

__version__ = "0.1.0"
__all__ = ["Phax", "PhaxError", "PhaxTimeout", "open_serial"]

log = logging.getLogger(__name__)
# A library must not print on its own: the application decides where logs go.
log.addHandler(logging.NullHandler())


class PhaxError(Exception):
    """The peer replied with an error."""


class PhaxTimeout(PhaxError):
    """The peer did not reply in time."""


def open_serial(device, baud=9600, timeout=1):
    """Open a serial port. The read timeout is what lets ``stop()`` return."""
    log.info("Opening %s at %d baud", device, baud)
    return serial.Serial(device, baud, timeout=timeout)


class Phax:
    """The Pi's side of the link to the Arduino.

    ``port`` needs ``readline()`` (returning b"" on timeout) and
    ``write(bytes)``, as a pyserial port has. Handlers run on the reader
    thread, so do not call ``request()`` from inside one.
    """

    def __init__(self, port):
        self._port = port
        self._handlers = {}
        self._pending = {}
        self._ids = itertools.count(1)
        self._write_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def on(self, topic, handler=None):
        """Register ``handler(data)`` for ``topic``. Also works as a decorator.

        For a request, the return value is sent back as the reply, and an
        exception is sent back as an error.
        """
        if handler is None:
            return lambda fn: self.on(topic, fn)
        self._handlers[topic] = handler
        return handler

    def send(self, topic, data=None):
        """Send a message without waiting for a reply."""
        self._write({"topic": topic, "data": data})

    def request(self, topic, data=None, timeout=2.0):
        """Send a request and return the reply's data. Needs ``start()``."""
        msg_id = next(self._ids)
        box = self._pending[msg_id] = queue.Queue(maxsize=1)
        try:
            self._write({"id": msg_id, "topic": topic, "data": data})
            reply = box.get(timeout=timeout)
        except queue.Empty:
            log.warning("Request %d %r got no reply within %ss", msg_id, topic, timeout)
            raise PhaxTimeout(f"no reply to {topic!r} within {timeout}s") from None
        finally:
            self._pending.pop(msg_id, None)
        if "error" in reply:
            log.warning("Request %d %r failed: %s", msg_id, topic, reply["error"])
            raise PhaxError(reply["error"])
        return reply.get("data")

    def handle(self, line):
        """Process one incoming line. Malformed lines are logged and skipped."""
        line = line.strip()
        if not line:
            return
        log.debug("<- %s", line)
        try:
            msg = json.loads(line)
        except ValueError as e:
            log.warning("Ignoring line that is not JSON (%s): %r", e, line)
            return
        if not isinstance(msg, dict):
            log.warning("Ignoring line that is not a JSON object: %r", line)
            return

        if "reply_to" in msg:
            self._deliver_reply(msg)
            return

        topic, msg_id = msg.get("topic"), msg.get("id")
        reply = {"reply_to": msg_id, "topic": topic}
        handler = self._handlers.get(topic) if isinstance(topic, str) else None
        if handler is None:
            log.warning("No handler for topic %r: %r", topic, line)
            reply["error"] = f"unknown topic {topic!r}"
        else:
            try:
                reply["data"] = handler(msg.get("data"))
            except Exception as e:  # noqa: BLE001 - report any failure to the peer
                log.exception("Handler for %r failed", topic)
                reply["error"] = str(e)
        if msg_id is not None:
            self._write(reply)

    def poll(self):
        """Read and handle one line. Returns False if nothing arrived."""
        line = self._port.readline()
        if line:
            self.handle(line.decode("utf-8", errors="replace"))
        return bool(line)

    def start(self):
        """Read and handle incoming lines on a background thread."""
        if self._thread is None:
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._run, name="phaxi-reader", daemon=True
            )
            self._thread.start()
            log.debug("Reader started")

    def stop(self):
        """Stop the reader. Returns within about one port timeout."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
            log.debug("Reader stopped")

    def _run(self):
        while not self._stop.is_set():
            try:
                self.poll()
            except Exception:  # noqa: BLE001 - e.g. the board was unplugged
                log.exception("Reading from the port failed, stopping the reader")
                return

    def _deliver_reply(self, msg):
        reply_to = msg["reply_to"]
        box = self._pending.get(reply_to) if type(reply_to) is int else None
        if box is None:
            log.warning("Ignoring reply to unknown request %r (late?)", reply_to)
        elif not box.empty():
            log.warning("Ignoring duplicate reply to request %r", reply_to)
        else:
            box.put(msg)

    def _write(self, msg):
        line = json.dumps(msg, separators=(",", ":"))
        log.debug("-> %s", line)
        with self._write_lock:
            self._port.write((line + "\n").encode())
