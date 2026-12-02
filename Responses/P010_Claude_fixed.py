from typing import List

class Solution:
    def searchInsert(self, nums: List[int], target: int) -> int:
        beg, end = 0, len(nums) - 1
        res = len(nums)
        while beg <= end:
            mid = (beg + end) // 2
            if nums[mid] >= target:
                res = mid
                end = mid - 1
            else:
                beg = mid + 1
        return res