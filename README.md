# Phaxi

A Python library for a Raspberry Pi to talk to an Arduino over USB serial, using one JSON message per line.

## Install

```bash
pip install phaxi
```

## Usage

```python
import time

from phaxi import Phax, PhaxTimeout, open_serial

port = open_serial("/dev/ttyACM0", 9600)
time.sleep(2)              # the Arduino resets when the port opens
pi = Phax(port)

@pi.on("uptime")           # message from the Arduino
def on_uptime(data):
    print("Arduino uptime:", data["ms"])

pi.start()                 # listen in the background

pi.send("led", {"on": True})              # send, no reply
try:
    print(pi.request("ping", timeout=2))  # send and wait for the reply
except PhaxTimeout:
    print("no reply")

pi.stop()
port.close()
```

Do not call `request()` inside a handler.

To see every message sent and received:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Arduino

Upload `examples/arduino/phaxi_led/phaxi_led.ino`. It needs the [ArduinoJson](https://arduinojson.org/) v7 library. It turns the LED on pin 13 on or off on `led`, answers `ping`, and sends `uptime` every 5 seconds.

To send a message from the Arduino:

```cpp
Serial.println("{\"topic\":\"temp\",\"data\":{\"c\":21.5}}");
```

## Message format

```json
{"topic": "led", "data": {"on": true}}
{"id": 7, "topic": "ping"}
{"reply_to": 7, "topic": "ping", "data": {"uptime": 12345}}
{"reply_to": 7, "topic": "ping", "error": "unknown topic"}
```

A message with an `id` expects a reply with the same number in `reply_to`.

## Development

```bash
make config   # install tools
make ci       # lint and test
```

## License

MIT
