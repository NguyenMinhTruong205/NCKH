from typing import List

class Solution:
    def firstMissingPositive(self, nums: List[int]) -> int:
        n = len(nums)
        i = 0

        while i < n:
            value = nums[i]
            if 1 <= value <= n and nums[value - 1] != value:
                nums[i], nums[value - 1] = nums[value - 1], nums[i]
            else:
                i += 1

        for i in range(n):
            if nums[i] != i + 1:
                return i + 1

        return n + 1