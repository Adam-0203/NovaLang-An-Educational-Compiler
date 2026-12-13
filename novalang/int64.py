"""Signed 64-bit arithmetic semantics for NovaLang."""

INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1


class IntegerOverflowError(ValueError):
    pass


def check_int64(value):
    if not INT64_MIN <= value <= INT64_MAX:
        raise IntegerOverflowError(
            f"Signed 64-bit integer overflow: {value}"
        )
    return value


def trunc_div(left, right):
    if right == 0:
        raise ZeroDivisionError("Division by zero")

    if left == INT64_MIN and right == -1:
        raise IntegerOverflowError("Division overflow")

    quotient = abs(left) // abs(right)

    if (left < 0) != (right < 0):
        quotient = -quotient

    return check_int64(quotient)


def calculate(op, left, right):
    if op == "+":
        return check_int64(left + right)
    if op == "-":
        return check_int64(left - right)
    if op == "*":
        return check_int64(left * right)
    if op == "/":
        return trunc_div(left, right)

    comparisons = {
        "<": left < right,
        ">": left > right,
        "<=": left <= right,
        ">=": left >= right,
        "==": left == right,
        "!=": left != right,
    }

    if op in comparisons:
        return int(comparisons[op])

    raise ValueError(f"Unknown operator: {op}")