"""Exercise 3 - Recursion. Student: Basel Qawasmi."""


def factorial(n):
    """Return n! recursively."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return 1
    return n * factorial(n - 1)


def fib(n):
    """Return the n-th Fibonacci number."""
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


def sum_digits(n):
    """Return the sum of the digits of n."""
    n = abs(n)
    if n < 10:
        return n
    return n % 10 + sum_digits(n // 10)


def is_palindrome(s):
    """Check if s is a palindrome (case-insensitive)."""
    s = s.lower()
    if len(s) <= 1:
        return True
    if s[0] != s[-1]:
        return False
    return is_palindrome(s[1:-1])


def flatten(lst):
    """Flatten a nested list."""
    if not lst:
        return []
    if isinstance(lst[0], list):
        return flatten(lst[0]) + flatten(lst[1:])
    return [lst[0]] + flatten(lst[1:])


if __name__ == "__main__":
    print(factorial(5))        # 120
    print(fib(10))             # 55
    print(sum_digits(-907))    # 16
    print(is_palindrome("Level"))  # True
    print(flatten([1, [2, [3, 4]], 5]))  # [1, 2, 3, 4, 5]
