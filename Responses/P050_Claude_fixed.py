from typing import List

class Solution:
    def threeSumClosest(self, nums: List[int], target: int) -> int:
        nums.sort()
        n = len(nums)
        closest = nums[0] + nums[1] + nums[2]
        for i in range(n - 2):
            start, end = i + 1, n - 1
            while start < end:
                total = nums[i] + nums[start] + nums[end]
                if abs(total - target) < abs(closest - target):
                    closest = total
                if total == target:
                    return total
                if total > target:
                    end -= 1
                else:
                    start += 1
        return closest