# Standard Library
import logging
import sys

# Third Party
import bunyan


def get_logger(name: str = __name__, level: int = logging.INFO):
    logger = logging.getLogger(name)

    logHandler = logging.StreamHandler(stream=sys.stdout)
    formatter = bunyan.BunyanFormatter()
    logHandler.setFormatter(formatter)
    logger.addHandler(logHandler)
    logger.setLevel(logging.DEBUG)
    return logger
