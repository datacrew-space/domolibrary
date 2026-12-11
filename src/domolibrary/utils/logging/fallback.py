"""Standard-library logger for the one case where the project logger cannot be used."""

import logging


def get_stdlib_logger(name: str) -> logging.Logger:
    """For reporting that the project logger itself failed."""
    return logging.getLogger(name)
