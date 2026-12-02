class Solution:
    def longestValidParentheses(self, s: str) -> int:
        left = right = mlen = 0
        
        for char in s:
            if char == '(':
                left += 1
            else:
                right += 1
            if left == right:
                mlen = max(mlen, 2 * right)
            elif right > left:
                left = right = 0
                
        left = right = 0
        for char in reversed(s):
            if char == '(':
                left += 1
            else:
                right += 1
            if left == right:
                mlen = max(mlen, 2 * left)
            elif left > right:
                left = right = 0
                
        return mlen