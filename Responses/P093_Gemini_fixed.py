class Solution:
    def getPermutation(self, n: int, k: int) -> str:
        factorial = [1] * n
        for i in range(1, n):
            factorial[i] = factorial[i - 1] * i
            
        numbers = [str(i) for i in range(1, n + 1)]
        k -= 1
        res = []
        
        for i in range(n - 1, -1, -1):
            idx, k = divmod(k, factorial[i])
            res.append(numbers.pop(idx))
            
        return "".join(res)