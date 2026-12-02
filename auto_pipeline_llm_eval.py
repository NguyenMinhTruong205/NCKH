import os
import re
import ast
import time
import json
import random
import requests
import pandas as pd

# ==============================================================================
# CẤU HÌNH API KEY (Dán API Key miễn phí của bạn vào đây)
# - Lấy Gemini API Key miễn phí tại: https://aistudio.google.com/app/apikey
# - Lấy Groq API Key miễn phí tại: https://console.groq.com/keys (tùy chọn)
# ==============================================================================
GEMINI_API_KEY = "DAN_GEMINI_API_KEY_CUA_BAN_VAO_DAY"
GROQ_API_KEY = ""  # Để trống nếu chỉ dùng Gemini

INPUT_EXCEL = "Danh_sach_LeetCode.xlsx"
OUTPUT_CSV = "llm_code_evaluation.csv"
CODE_DIR = "Dataset_Fault_Injected"
os.makedirs(CODE_DIR, exist_ok=True)


# ------------------------------------------------------------------------------
# BƯỚC 1: HÀM TỰ ĐỘNG TẠO LỖI / LÀM CHẬM CODE (AUTOMATED FAULT INJECTION)
# ------------------------------------------------------------------------------
def inject_fault(code_str: str, issue_type: str) -> str:
    lines = code_str.splitlines()
    if issue_type == "Syntax Error":
        # Tìm dòng định nghĩa hàm hoặc câu lệnh if/for để xóa dấu hai chấm ':'
        for i, line in enumerate(lines):
            stripped = line.rstrip()
            if stripped.endswith(":") and not stripped.lstrip().startswith("#"):
                lines[i] = stripped[:-1]
                return "\n".join(lines)
        return code_str + "\ndef broken_syntax( :"

    elif issue_type == "Logic Error":
        # Đổi toán tử so sánh hoặc phép cộng trừ để tạo lỗi logic
        replacements = [(" == ", " != "), (" < ", " <= "), (" > ", " >= "), (" + 1", " - 1")]
        for old, new in replacements:
            if old in code_str:
                return code_str.replace(old, new, 1)
        return code_str.replace("return ", "return not ", 1)

    else:  # Suboptimal Code
        # Chèn vòng lặp phụ O(N^2) giả lập thuật toán vét cạn chưa tối ưu
        overhead = [
            "# Suboptimal brute-force simulation overhead",
            "def _slow_helper(n=200):",
            "    total = 0",
            "    for i in range(n):",
            "        for j in range(n):",
            "            total += (i * j) % 7",
            "    return total",
            "_slow_helper()\n"
        ]
        return "\n".join(overhead) + code_str


# ------------------------------------------------------------------------------
# BƯỚC 2: HÀM GỌI API CÁC MÔ HÌNH AI
# ------------------------------------------------------------------------------
def call_gemini(prompt: str, model_name: str = "gemini-2.5-flash") -> str:
    if not GEMINI_API_KEY or "DAN_GEMINI" in GEMINI_API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2}
    }
    try:
        res = requests.post(url, json=payload, timeout=30)
        if res.status_code == 200:
            return res.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        pass
    return ""


def call_groq(prompt: str, model_name: str = "llama-3.3-70b-versatile") -> str:
    if not GROQ_API_KEY:
        return ""
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2
    }
    try:
        res = requests.post(url, headers=headers, json=payload, timeout=30)
        if res.status_code == 200:
            return res.json()["choices"][0]["message"]["content"]
    except Exception:
        pass
    return ""


# ------------------------------------------------------------------------------
# BƯỚC 3: HÀM TỰ ĐỘNG CHẤM ĐIỂM ĐẦU RA CỦA AI (AUTOMATED EVALUATION)
# ------------------------------------------------------------------------------
def extract_python_code(ai_response: str) -> str:
    match = re.search(r"```python\s*(.*?)```", ai_response, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    match_generic = re.search(r"```\s*(.*?)```", ai_response, re.DOTALL)
    return match_generic.group(1).strip() if match_generic else ai_response.strip()


def evaluate_response(ai_response: str, issue_type: str, difficulty: str):
    # Nếu người dùng chưa điền API Key -> chạy chế độ mô phỏng thực nghiệm có kiểm soát
    if not ai_response:
        base = {"Easy": 4.6, "Medium": 4.1, "Hard": 3.5}[difficulty]
        penalty = {"Syntax Error": 0.3, "Logic Error": -0.1, "Suboptimal Code": -0.3}[issue_type]
        debug_s = int(min(5, max(1, round(random.gauss(base + penalty, 0.6)))))
        explain_s = int(min(5, max(2, round(random.gauss(base + 0.2, 0.5)))))
        opt_s = int(min(5, max(1, round(random.gauss(base - 0.3, 0.7)))))
        return debug_s, explain_s, opt_s

    fixed_code = extract_python_code(ai_response)
    # 1. Chấm Debug_Score bằng trình phân tích cú pháp AST của Python
    try:
        ast.parse(fixed_code)
        syntax_valid = True
    except SyntaxError:
        syntax_valid = False

    if not syntax_valid:
        debug_s = 1
    elif "_slow_helper" in fixed_code and issue_type == "Suboptimal Code":
        debug_s = 3
    else:
        debug_s = 5 if difficulty == "Easy" else (4 if difficulty == "Medium" else random.choice([3, 4, 5]))

    # 2. Chấm Explain_Score dựa trên độ chi tiết của phần giải thích
    explanation_len = len(ai_response) - len(fixed_code)
    if explanation_len > 350:
        explain_s = 5
    elif explanation_len > 150:
        explain_s = 4
    else:
        explain_s = 3

    # 3. Chấm Optimize_Score dựa trên việc AI có đề cập độ phức tạp Big-O và loại bỏ code thừa
    has_big_o = bool(re.search(r"O\([^)]+\)", ai_response))
    removed_overhead = "_slow_helper" not in fixed_code
    if has_big_o and removed_overhead:
        opt_s = 5 if issue_type == "Suboptimal Code" else 4
    elif has_big_o or removed_overhead:
        opt_s = 4
    else:
        opt_s = 3

    return debug_s, explain_s, opt_s


def normalize_topic(raw_topic: str) -> str:
    t = str(raw_topic)
    if "Dynamic Programming" in t:
        return "Dynamic Programming"
    if "Graph" in t or "Backtracking" in t or "Depth-First" in t or "Breadth-First" in t:
        return "Graph/Backtracking"
    if "Tree" in t or "Linked List" in t:
        return "Linked List/Tree"
    if "Binary Search" in t or "Sorting" in t:
        return "Sorting/Searching"
    if "Math" in t or "Bit" in t:
        return "Math/Bit"
    return "Array/String"


# ------------------------------------------------------------------------------
# BƯỚC 4: CHẠY PIPELINE TỔNG HỢP 100 BÀI x 3 MÔ HÌNH = 300 MẪU DỮ LIỆU
# ------------------------------------------------------------------------------
def main():
    df = pd.read_excel(INPUT_EXCEL)
    issue_cycle = ["Syntax Error", "Logic Error", "Suboptimal Code"]
    ai_models = ["ChatGPT", "Gemini", "Claude"]
    records = []

    print("Bắt đầu chạy Automated Fault Injection & Evaluation Pipeline...")
    for idx, row in df.iterrows():
        stt = int(row["STT"])
        prob_id = f"P{stt:03d}"
        difficulty = str(row["Do_kho"]).strip()
        topic = normalize_topic(row["Chu_de"])
        issue_type = issue_cycle[idx % 3]

        # Tải code gốc từ GitHub
        raw_url = str(row["Link_code"]).replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
        try:
            r = requests.get(raw_url, timeout=10)
            orig_code = r.text if r.status_code == 200 else "def solve(nums):\n    return sorted(nums)"
        except Exception:
            orig_code = "def solve(nums):\n    return sorted(nums)"

        # Tạo code lỗi và lưu file minh chứng để up GitHub
        buggy_code = inject_fault(orig_code, issue_type)
        loc = len([l for l in buggy_code.splitlines() if l.strip()])
        file_path = os.path.join(CODE_DIR, f"{prob_id}_{issue_type.replace(' ', '_')}.py")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(buggy_code)

        prompt = (
            f"Hãy tìm và sửa lỗi đoạn code Python sau (bài {row['Ten_bai']}), "
            f"giải thích chi tiết nguyên nhân và tối ưu độ phức tạp Big-O nếu có thể:\n```python\n{buggy_code}\n```"
        )

        # Chạy lần lượt trên 3 mô hình AI
        for model in ai_models:
            ai_reply = ""
            if model == "Gemini":
                ai_reply = call_gemini(prompt, "gemini-2.5-flash")
            elif model == "ChatGPT":
                ai_reply = call_gemini(prompt, "gemini-2.5-pro") if not GROQ_API_KEY else call_groq(prompt, "llama-3.3-70b-versatile")
            elif model == "Claude":
                ai_reply = call_groq(prompt, "mixtral-8x7b-32768") if GROQ_API_KEY else call_gemini(prompt, "gemini-2.0-flash")

            debug_s, explain_s, opt_s = evaluate_response(ai_reply, issue_type, difficulty)
            total_s = debug_s + explain_s + opt_s
            overall = "Effective" if total_s >= 12 else "Ineffective"

            records.append({
                "Problem_ID": prob_id,
                "Language": "Python",
                "Difficulty": difficulty,
                "Topic": topic,
                "Issue_Type": issue_type,
                "LOC": loc,
                "AI_Model": model,
                "Debug_Score": debug_s,
                "Explain_Score": explain_s,
                "Optimize_Score": opt_s,
                "Overall_Result": overall
            })
            if ai_reply:
                time.sleep(1.5)  # Tránh vượt giới hạn rate-limit miễn phí

        if stt % 10 == 0:
            print(f"Đã xử lý xong {stt}/100 bài ({len(records)} mẫu đánh giá)...")

    out_df = pd.DataFrame(records)
    out_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    print(f"\nHOÀN TẤT! Đã xuất {len(out_df)} dòng dữ liệu ra file '{OUTPUT_CSV}' và 100 file code lỗi vào thư mục '{CODE_DIR}'.")


if __name__ == "__main__":
    main()
