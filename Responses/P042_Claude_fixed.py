class Solution:
    def lengthOfLongestSubstring(self, s: str) -> int:
        last = {}
        i = 0
        best = 0
        for j, c in enumerate(s):
            if c in last and last[c] >= i:
                i = last[c] + 1
            last[c] = j
            best = max(best, j - i + 1)
        return best