# Copyright 2023 Clivern. All rights reserved.
# Use of this source code is governed by the MIT
# license that can be found in the LICENSE file.

"""Helper functions."""

import logging

import serial

log = logging.getLogger(__name__)


def open_serial(device, baud=9600, timeout=1):
    """Open a serial port. The read timeout is what lets ``stop()`` return."""
    log.info("Opening %s at %d baud", device, baud)
    return serial.Serial(device, baud, timeout=timeout)
