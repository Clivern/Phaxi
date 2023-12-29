# Copyright 2023 Clivern. All rights reserved.
# Use of this source code is governed by the MIT
# license that can be found in the LICENSE file.

"""Talk to an Arduino from a Raspberry Pi over serial, one JSON message per line.

Each message is one JSON object on its own line:

    {"topic": "led", "data": {"on": true}}            event, no reply
    {"id": 7, "topic": "ping"}                         request
    {"reply_to": 7, "topic": "ping", "data": {...}}    reply
    {"reply_to": 7, "topic": "ping", "error": "..."}   failed reply

Logs go to the "phaxi" logger. Every message sent and received is logged at
DEBUG; problems are logged at WARNING or ERROR.
"""

import logging

from .errors import PhaxError, PhaxTimeout
from .helpers import open_serial
from .phax import Phax

__version__ = "0.1.0"
__all__ = ["Phax", "PhaxError", "PhaxTimeout", "open_serial"]

# A library must not print on its own: the application decides where logs go.
logging.getLogger(__name__).addHandler(logging.NullHandler())
