"""Abstract base class for all transaction parsers."""

from abc import ABC, abstractmethod
from typing import BinaryIO
from schemas import NormalizedTransaction


class BaseParser(ABC):
    """Abstract parser interface. Each processor parser must implement this."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the source identifier (e.g., 'tokopay', 'danalink')."""
        ...

    @property
    @abstractmethod
    def expected_format(self) -> str:
        """Return expected file format ('csv' or 'json')."""
        ...

    @abstractmethod
    def validate(self, content: bytes) -> tuple[bool, str]:
        """
        Validate that the file content matches expected format.
        Returns (is_valid, error_message).
        """
        ...

    @abstractmethod
    def parse(self, content: bytes) -> list[NormalizedTransaction]:
        """
        Parse file content into a list of NormalizedTransactions.
        Handles all format-specific quirks.
        """
        ...
