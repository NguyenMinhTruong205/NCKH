from typing import List

class Solution:
    def spiralOrder(self, matrix: List[List[int]]) -> List[int]:
        if not matrix or not matrix[0]:
            return []
        m = len(matrix)
        n = len(matrix[0])
        k = 2 * min(m, n)
        dx = [0, 1, 0, -1]
        dy = [1, 0, -1, 0]
        x, y = 0, -1
        res = []
        for d in range(k):
            for _ in range(n):
                x += dx[d % 4]
                y += dy[d % 4]
                res.append(matrix[x][y])
            m, n = n, m - 1
        return res