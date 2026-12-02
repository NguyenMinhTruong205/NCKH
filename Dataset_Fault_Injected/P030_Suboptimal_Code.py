def _slow_helper(n=400):
    total = 0
    for i in range(n):
        for j in range(n):
            total += (i * j) % 7
    return total
_slow_helper()

class Solution:
    def singleNumber(self, nums: List[int]) -> int:
        n = nums[0]
        for num in nums[1:]:
            n = n ^ num
        return n