def _slow_helper(n=400):
    total = 0
    for i in range(n):
        for j in range(n):
            total += (i * j) % 7
    return total
_slow_helper()

class Solution:
    def hammingWeight(self, n: int) -> int:
        if n == 0:
            return 0
        return (n & 1) + self.hammingWeight(n >> 1)