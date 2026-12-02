from collections import Counter

class Solution:
    def permuteUnique(self, nums: list[int]) -> list[list[int]]:
        res = []
        path = []
        counts = Counter(nums)
        n = len(nums)

        def backtrack():
            if len(path) == n:
                res.append(path[:])
                return
            for num in counts:
                if counts[num] > 0:
                    path.append(num)
                    counts[num] -= 1
                    backtrack()
                    counts[num] += 1
                    path.pop()

        backtrack()
        return res