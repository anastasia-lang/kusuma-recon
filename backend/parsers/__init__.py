"""Transaction file parsers for various payment processors."""

from parsers.internal import InternalParser
from parsers.tokopay import TokopayParser
from parsers.danalink import DanalinkParser
from parsers.payasia import PayasiaParser
from parsers.globalcard import GlobalcardParser

PARSER_MAP = {
    "internal": InternalParser,
    "tokopay": TokopayParser,
    "danalink": DanalinkParser,
    "payasia": PayasiaParser,
    "globalcard": GlobalcardParser,
}


def get_parser(source: str):
    """Get the appropriate parser for a given source type."""
    parser_cls = PARSER_MAP.get(source)
    if not parser_cls:
        raise ValueError(f"Unknown source type: {source}. Valid types: {list(PARSER_MAP.keys())}")
    return parser_cls()
