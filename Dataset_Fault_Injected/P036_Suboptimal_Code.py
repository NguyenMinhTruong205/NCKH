def _slow_helper(n=400):
    total = 0
    for i in range(n):
        for j in range(n):
            total += (i * j) % 7
    return total
_slow_helper()

class Solution:
    def majorityElement(self, nums: List[int]) -> int:
        n = len(nums)
        ctr = 1
        maj = nums[0]
        for i in range(1, n):
            if ctr == 0:
                maj = nums[i]
            if nums[i] != maj:
                ctr -= 1
            else:
                ctr += 1
        return maj