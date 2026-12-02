class Solution:
    def maxProfit(self, prices: list[int]) -> int:
        res = 0
        min_past_value = float('inf')
        for price in prices:
            if price < min_past_value:
                min_past_value = price
            elif price - min_past_value > res:
                res = price - min_past_value
        return res