"""py-extra-terminal: Attachmate EXTRA! X-treme terminal automation."""
from . import keys
from .client import Extra, ExtraError, Screen, ScreenTimeout, Session, escape_text, retry

try:
    from importlib.metadata import PackageNotFoundError
    from importlib.metadata import version as _version
    try:
        __version__ = _version("py-extra-terminal")
    except PackageNotFoundError:  # running from source without installation
        __version__ = "0.0.0"
except ImportError:  # pragma: no cover
    __version__ = "0.0.0"

__all__ = [
    "Extra", "Session", "Screen", "ExtraError", "ScreenTimeout",
    "retry", "escape_text", "keys", "__version__",
]
