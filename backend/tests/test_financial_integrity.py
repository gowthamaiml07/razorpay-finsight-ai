import pytest

from app.core.errors import APIError
from app.services.financial_integrity import allocate_paise, assert_paise


def test_assert_paise_accepts_integer() -> None:
    assert assert_paise(125000) == 125000


@pytest.mark.parametrize("value", [12.5, True, "100"])
def test_assert_paise_rejects_non_integers(value: object) -> None:
    with pytest.raises(APIError):
        assert_paise(value)


def test_allocate_paise_is_exact_and_deterministic() -> None:
    result = allocate_paise(1001, [1, 1, 1])
    assert sum(result) == 1001
    assert result == allocate_paise(1001, [1, 1, 1])
    assert max(result) - min(result) <= 1


def test_allocate_paise_rejects_invalid_weights() -> None:
    with pytest.raises(APIError):
        allocate_paise(100, [0, 0])
