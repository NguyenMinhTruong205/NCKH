from typing import List

class Solution:
    def largestRectangleArea(self, heights: List[int]) -> int:
        stack = []  # (vị trí bắt đầu, chiều cao)
        best = 0
        for i, h in enumerate(heights + [0]):
            start = i
            while stack and stack[-1][1] >= h:
                s, hh = stack.pop()
                best = max(best, hh * (i - s))
                start = s
            stack.append((start, h))
        return best