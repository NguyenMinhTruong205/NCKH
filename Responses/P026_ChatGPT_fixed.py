from typing import List

class Solution:
    def generate(self, numRows: int) -> List[List[int]]:
        triangle = []

        for row_index in range(numRows):
            row = [1] * (row_index + 1)

            for j in range(1, row_index):
                row[j] = triangle[row_index - 1][j - 1] + triangle[row_index - 1][j]

            triangle.append(row)

        return triangle