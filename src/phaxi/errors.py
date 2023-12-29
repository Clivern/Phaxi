# Copyright 2023 Clivern. All rights reserved.
# Use of this source code is governed by the MIT
# license that can be found in the LICENSE file.

"""Exceptions raised by phaxi."""


class PhaxError(Exception):
    """The peer replied with an error."""


class PhaxTimeout(PhaxError):
    """The peer did not reply in time."""
