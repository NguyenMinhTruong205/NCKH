from typing import List

class Solution:
    def twoSum(self, nums: List[int], target: int) -> List[int]:
        exists = {}
        for i, num in enumerate(nums):
            complement = target - num
            if complement in exists:
                return [exists[complement], i]
            exists[num] = i
        return []