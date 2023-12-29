=========
Changelog
=========

Version 0.1.1
=============

- The package is split into modules: ``phaxi.errors`` (``PhaxError``, ``PhaxTimeout``), ``phaxi.helpers`` (``open_serial()``) and ``phaxi.phax`` (``Phax``). The public API is unchanged: everything is still imported from ``phaxi``.
- Test files carry the license header.
- Added an ``examples`` directory.

Version 0.1.0
=============

- Initial release: two-way JSON messaging over serial, for use as a Python package.
- Library API: ``Phax`` with ``on()``, ``send()``, ``request()``, ``start()`` and ``stop()``, plus ``open_serial()``.
- The whole library is one module, ``phaxi``.
- Logging to the ``phaxi`` logger: every message at DEBUG, problems at WARNING, handler and port failures at ERROR with a traceback. Nothing is printed unless the application configures logging.
- The reader thread logs and stops if the port fails, instead of dying silently.
- A reply whose ``reply_to`` is not an integer is ignored instead of stopping the reader thread.
- Arduino example sketch in ``examples/arduino/phaxi_led``.
- Tests run on an in-memory link, so no hardware is needed.
- Project tooling: ``make ci`` runs lint and tests on Python 3.10 to 3.14, and ``make build`` checks the distribution with twine.
