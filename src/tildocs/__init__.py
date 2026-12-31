"""Local, structured extraction from documents."""
from .core import Document, Section, ExtractionError, extract

__all__ = ["Document", "Section", "ExtractionError", "extract"]
__version__ = "0.1.0"
