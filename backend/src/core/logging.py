import logging
import sys
from pathlib import Path

DEFAULT_LOG_FORMAT = "%(levelname)s:%(name)s:%(message)s"


def configure_logging(level: str = "INFO") -> None:
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(DEFAULT_LOG_FORMAT))
        root_logger.addHandler(handler)

    logging.getLogger("src").setLevel(numeric_level)
    logging.getLogger("main").setLevel(numeric_level)


def get_logger(filename: str) -> logging.Logger:
    """Return a module logger from either __name__ or __file__."""
    return logging.getLogger(_logger_name(filename))


def _logger_name(filename: str) -> str:
    if not filename:
        return "app"
    if "/" not in filename and "\\" not in filename:
        return filename.removesuffix(".py")

    path = Path(filename)
    parts = path.with_suffix("").parts
    if "src" in parts:
        src_index = parts.index("src")
        return ".".join(parts[src_index:])
    return path.stem
