"""Exercise 3 - Recursion. Student: Dana Levi (resubmission)."""
from functools import lru_cache


def factorial(n: int) -> int:
    """Return n! recursively. Raises ValueError for negative n."""
    if n < 0:
        raise ValueError("factorial is not defined for negative numbers")
    if n <= 1:
        return 1
    return n * factorial(n - 1)


@lru_cache(maxsize=None)
def fib(n: int) -> int:
    """Return the n-th Fibonacci number using memoization (O(n))."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


def sum_digits(n: int) -> int:
    """Return the sum of the digits of n (works for negative numbers)."""
    n = abs(n)
    if n < 10:
        return n
    return n % 10 + sum_digits(n // 10)


def is_palindrome(s: str) -> bool:
    """Check recursively whether s is a palindrome, ignoring case and non-letters."""
    if len(s) <= 1:
        return True
    if not s[0].isalpha():
        return is_palindrome(s[1:])
    if not s[-1].isalpha():
        return is_palindrome(s[:-1])
    if s[0].lower() != s[-1].lower():
        return False
    return is_palindrome(s[1:-1])


def flatten(lst: list) -> list:
    """Flatten an arbitrarily nested list recursively."""
    if not lst:
        return []
    head, tail = lst[0], lst[1:]
    if isinstance(head, list):
        return flatten(head) + flatten(tail)
    return [head] + flatten(tail)


if __name__ == "__main__":
    assert factorial(0) == 1 and factorial(5) == 120
    try:
        factorial(-1)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    assert fib(0) == 0 and fib(10) == 55 and fib(80) == 23416728348467685
    assert sum_digits(1234) == 10 and sum_digits(-907) == 16 and sum_digits(0) == 0
    assert is_palindrome("A man, a plan, a canal: Panama!")
    assert not is_palindrome("hello")
    assert is_palindrome("")
    assert flatten([1, [2, [3, 4]], 5]) == [1, 2, 3, 4, 5]
    assert flatten([[], [[[]]]]) == []
    print("All tests passed")
