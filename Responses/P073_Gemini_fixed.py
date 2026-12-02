class Solution:
    def canJump(self, nums: list[int]) -> bool:
        leftmost = len(nums) - 1
        for i in range(len(nums) - 2, -1, -1):
            if i + nums[i] >= leftmost:
                leftmost = i
        return leftmost == 0