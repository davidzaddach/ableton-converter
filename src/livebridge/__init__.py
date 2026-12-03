"""LiveBridge - Ableton Live project backward compatibility converter.

The package is intentionally independent of the CLI so that the conversion
engine can be embedded in other tools or a future GUI.
"""

from .als_reader import AlsDocument, AlsFormatError, read_als
from .version import LiveVersion

__all__ = ["AlsDocument", "AlsFormatError", "LiveVersion", "read_als"]
__version__ = "0.1.0"
