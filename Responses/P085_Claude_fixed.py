from collections import Counter
from typing import List

class Solution:
    def findSubstring(self, s: str, words: List[str]) -> List[int]:
        n = len(s)
        if not s or not words:
            return []
        k = len(words)
        wl = len(words[0])
        if n < k * wl:
            return []
        need = Counter(words)
        res = []
        for off in range(wl):
            left = off
            count = 0
            seen = Counter()
            for right in range(off, n - wl + 1, wl):
                w = s[right:right + wl]
                if w in need:
                    seen[w] += 1
                    count += 1
                    while seen[w] > need[w]:
                        lw = s[left:left + wl]
                        seen[lw] -= 1
                        count -= 1
                        left += wl
                    if count == k:
                        res.append(left)
                        lw = s[left:left + wl]
                        seen[lw] -= 1
                        count -= 1
                        left += wl
                else:
                    seen.clear()
                    count = 0
                    left = right + wl
        return res