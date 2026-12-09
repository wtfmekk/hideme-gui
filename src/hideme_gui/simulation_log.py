"""Local, opt-in or interactive-terminal-only simulation diagnostics."""
import logging
import sys


def terminal_logger(stream=None, *, enabled=None):
    """Return a private logger; never configure root logging or write files.

    Default to an interactive terminal so desktop launches do not create
    application diagnostic history in session journals. Explicit opt-in
    permits output redirected to a developer's chosen destination.
    """
    if stream is None:
        stream = sys.stderr
    if enabled is None:
        enabled = bool(stream is not None and getattr(stream, "isatty", lambda: False)())
    if not enabled or stream is None:
        return None
    logger = logging.Logger("hideme_gui.simulation", logging.INFO)
    logger.propagate = False
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [SIM] %(levelname)s %(message)s", datefmt="%H:%M:%S"
    ))
    logger.addHandler(handler)
    return logger
