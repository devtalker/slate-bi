"""DialectAdapter exports."""

from slate_gateway.dialects.base import DialectAdapter, QueryResult
from slate_gateway.dialects.dm8 import Dm8Adapter
from slate_gateway.dialects.inceptor import InceptorAdapter
from slate_gateway.dialects.sqlite import SqliteAdapter

__all__ = [
    "DialectAdapter",
    "Dm8Adapter",
    "InceptorAdapter",
    "QueryResult",
    "SqliteAdapter",
]
