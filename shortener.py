CHARSET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = 62  # len(CHARSET) = 62

def encode(num: int) -> str:
    """Convert a positive integer to a base62 string."""
    if num == 0:
        return CHARSET[0]
    result = []
    while num:
        result.append(CHARSET[num % BASE])
        num //= BASE
    return "".join(reversed(result))

def decode(code: str) -> int:
    """Convert a base62 string back to an integer."""
    result = 0
    for char in code:
        result = result * BASE + CHARSET.index(char)
    return result