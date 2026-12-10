from app.core.errors import APIError


def assert_paise(value: int, field_name: str = "amount") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise APIError(
            status_code=422,
            code="invalid_money_type",
            message=f"{field_name} must be an integer number of paise.",
        )
    if value < 0:
        raise APIError(
            status_code=422,
            code="invalid_money_value",
            message=f"{field_name} cannot be negative.",
        )
    return value


def allocate_paise(total_paise: int, weights: list[int]) -> list[int]:
    total = assert_paise(total_paise, "total_paise")
    if not weights or any(weight <= 0 for weight in weights):
        raise APIError(
            status_code=422,
            code="invalid_allocation_weights",
            message="Allocation weights must contain at least one positive integer.",
        )

    weight_sum = sum(weights)
    base, divisor_remainder = divmod(total, weight_sum)
    allocations = [base * weight for weight in weights]
    remainders = [divisor_remainder * weight for weight in weights]
    extra = [(remainder % weight_sum, -index) for index, remainder in enumerate(remainders)]
    order = sorted(range(len(weights)), key=lambda index: extra[index], reverse=True)
    left = total - sum(allocations)
    for index in order[:left]:
        allocations[index] += 1
    return allocations
