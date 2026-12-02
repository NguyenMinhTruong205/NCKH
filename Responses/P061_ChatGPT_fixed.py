class Solution:
    def countAndSay(self, n: int) -> str:
        if n == 1:
            return "1"

        previous = self.countAndSay(n - 1)
        result = []
        i = 0

        while i < len(previous):
            j = i
            while j < len(previous) and previous[j] == previous[i]:
                j += 1

            result.append(str(j - i))
            result.append(previous[i])
            i = j

        return ''.join(result)