from contextlib import contextmanager
from contextvars import ContextVar, Token
from collections.abc import Generator

from app.core.config import settings

_merchant_id: ContextVar[str | None] = ContextVar("finsight_merchant_id", default=None)


def get_merchant_id() -> str:
    return _merchant_id.get() or settings.demo_merchant_id


def set_merchant_id(merchant_id: str) -> Token[str | None]:
    return _merchant_id.set(merchant_id)


def reset_merchant_id(token: Token[str | None]) -> None:
    _merchant_id.reset(token)


@contextmanager
def merchant_scope(merchant_id: str) -> Generator[None, None, None]:
    token = set_merchant_id(merchant_id)
    try:
        yield
    finally:
        reset_merchant_id(token)
