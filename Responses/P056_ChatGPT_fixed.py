class Solution:
    def divide(self, dividend: int, divisor: int) -> int:
        if divisor == 0:
            raise ZeroDivisionError("division by zero")

        sign = -1 if (dividend < 0) != (divisor < 0) else 1
        a, b = abs(dividend), abs(divisor)
        quotient = 0

        while a >= b:
            shift = 0
            while a >= (b << (shift + 1)):
                shift += 1

            quotient += 1 << shift
            a -= b << shift

        quotient *= sign
        return min(max(quotient, -2147483648), 2147483647)