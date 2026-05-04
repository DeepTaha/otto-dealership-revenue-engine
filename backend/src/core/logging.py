import logging
from pathlib import Path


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
