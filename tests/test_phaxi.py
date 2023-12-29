# Copyright 2023 Clivern. All rights reserved.
# Use of this source code is governed by the MIT
# license that can be found in the LICENSE file.

import json
import logging
import queue
import time

import pytest

from phaxi import Phax, PhaxError, PhaxTimeout


class Endpoint:
    """One end of a serial line. Lines written here are read by its peer."""

    def __init__(self):
        self.peer = None
        self.inbox = queue.Queue()
        self.written = []

    def write(self, data):
        self.written.append(data)
        if self.peer is not None:
            self.peer.inbox.put(data)
        return len(data)

    def readline(self):
        try:
            return self.inbox.get(timeout=0.01)
        except queue.Empty:
            time.sleep(0.001)
            return b""

    def frames(self):
        return [json.loads(line) for line in self.written]


def link():
    """Two connected endpoints: what one writes, the other reads."""
    a, b = Endpoint(), Endpoint()
    a.peer, b.peer = b, a
    return a, b


def test_send_writes_one_json_line():
    end = Endpoint()
    Phax(end).send("led", {"on": True})

    assert end.written == [b'{"topic":"led","data":{"on":true}}\n']


def test_incoming_message_calls_handler():
    end = Endpoint()
    phax = Phax(end)
    received = []
    phax.on("temp", received.append)

    phax.handle('{"topic": "temp", "data": {"c": 21.5}}\n')

    assert received == [{"c": 21.5}]


def test_handler_decorator():
    phax = Phax(Endpoint())
    received = []

    @phax.on("led")
    def led(data):
        received.append(data)

    phax.handle('{"topic": "led", "data": {"on": false}}')

    assert received == [{"on": False}]


def test_return_value_is_sent_as_reply():
    end = Endpoint()
    phax = Phax(end)
    phax.on("ping", lambda data: {"pong": True})

    phax.handle('{"id": 4, "topic": "ping"}')

    assert end.frames() == [{"reply_to": 4, "topic": "ping", "data": {"pong": True}}]


def test_handler_exception_is_sent_as_error_reply():
    end = Endpoint()
    phax = Phax(end)

    def broken(data):
        raise ValueError("boom")

    phax.on("ping", broken)
    phax.handle('{"id": 4, "topic": "ping"}')

    assert end.frames() == [{"reply_to": 4, "topic": "ping", "error": "boom"}]


def test_unknown_topic_request_gets_error_reply():
    end = Endpoint()
    Phax(end).handle('{"id": 9, "topic": "nope"}')

    assert end.frames()[0]["reply_to"] == 9
    assert "unknown topic" in end.frames()[0]["error"]


def test_send_without_id_gets_no_reply():
    end = Endpoint()
    phax = Phax(end)
    phax.on("ping", lambda data: {"pong": True})

    phax.handle('{"topic": "ping"}')

    assert end.written == []


@pytest.mark.parametrize(
    "line",
    [
        "",
        "garbage",
        "[1, 2]",
        '{"data": 1}',
        '"just a string"',
        '{"topic": 5}',
        '{"reply_to": [1], "topic": "x"}',
        '{"reply_to": "7", "topic": "x"}',
    ],
)
def test_bad_lines_are_ignored(line):
    end = Endpoint()
    Phax(end).handle(line)

    assert end.written == []


def test_two_way_request_and_reply():
    """Each side sends a request and the other side answers it."""
    a, b = link()
    arduino, pi = Phax(a), Phax(b)
    led_state = {}

    def set_led(data):
        led_state.update(data)
        return {"ok": True}

    arduino.on("led", set_led)
    pi.on("ping", lambda data: {"pong": True})

    arduino.start()
    pi.start()
    try:
        assert pi.request("led", {"on": True}) == {"ok": True}
        assert led_state == {"on": True}
        assert arduino.request("ping") == {"pong": True}
    finally:
        pi.stop()
        arduino.stop()


def test_send_from_arduino_reaches_pi_handler():
    a, b = link()
    arduino, pi = Phax(a), Phax(b)
    temps = queue.Queue()
    pi.on("temp", temps.put)

    pi.start()
    try:
        arduino.send("temp", {"c": 21.5})
        assert temps.get(timeout=1) == {"c": 21.5}
    finally:
        pi.stop()


def test_request_raises_on_error_reply():
    a, b = link()
    arduino, pi = Phax(a), Phax(b)

    def broken(data):
        raise RuntimeError("sensor offline")

    arduino.on("read", broken)

    arduino.start()
    pi.start()
    try:
        with pytest.raises(PhaxError, match="sensor offline"):
            pi.request("read")
    finally:
        pi.stop()
        arduino.stop()


def test_request_times_out_without_a_peer():
    phax = Phax(Endpoint())
    phax.start()
    try:
        with pytest.raises(PhaxTimeout):
            phax.request("ping", timeout=0.1)
    finally:
        phax.stop()


def test_reply_with_unhashable_reply_to_is_ignored():
    """Regression: a list as reply_to crashed the reader thread."""
    phax = Phax(Endpoint())
    phax.handle('{"reply_to": [1], "topic": "ping"}')
    phax.handle('{"reply_to": "7", "topic": "ping"}')


def test_poll_reads_one_line_from_port():
    end = Endpoint()
    phax = Phax(end)
    received = []
    phax.on("temp", received.append)
    end.inbox.put(b'{"topic": "temp", "data": 3}\n')

    assert phax.poll() is True
    assert phax.poll() is False
    assert received == [3]


def test_traffic_is_logged_at_debug(caplog):
    end = Endpoint()
    phax = Phax(end)
    phax.on("ping", lambda data: {"pong": True})

    with caplog.at_level(logging.DEBUG, logger="phaxi"):
        phax.handle('{"id": 1, "topic": "ping"}\n')

    assert caplog.messages == [
        '<- {"id": 1, "topic": "ping"}',
        '-> {"reply_to":1,"topic":"ping","data":{"pong":true}}',
    ]


def test_handler_failure_is_logged_with_traceback(caplog):
    phax = Phax(Endpoint())

    def broken(data):
        raise ValueError("boom")

    phax.on("ping", broken)
    phax.handle('{"id": 4, "topic": "ping"}')

    record = caplog.records[-1]
    assert record.levelno == logging.ERROR
    assert record.exc_info[0] is ValueError


def test_unknown_topic_and_late_reply_are_warned(caplog):
    phax = Phax(Endpoint())

    phax.handle('{"topic": "nope"}')
    phax.handle('{"reply_to": 99, "topic": "ping"}')

    assert "No handler for topic 'nope'" in caplog.messages[0]
    assert "unknown request 99" in caplog.messages[1]


def test_reader_logs_and_stops_when_port_fails(caplog):
    class BrokenPort(Endpoint):
        def readline(self):
            raise OSError("device unplugged")

    phax = Phax(BrokenPort())
    phax.start()
    phax._thread.join(timeout=1)

    assert not phax._thread.is_alive()
    assert "stopping the reader" in caplog.messages[-1]
    assert caplog.records[-1].exc_info[0] is OSError
    phax.stop()
