"""
Pipeline đánh giá LLM sửa lỗi code Python - PHIÊN BẢN 2 (dữ liệu thật, không mô phỏng).

Nguyên tắc: KHÔNG có nhánh sinh số ngẫu nhiên, KHÔNG có fallback giả.
Nếu thiếu API key / thiếu test case / gọi API lỗi -> dòng đó bị BỎ QUA và được ghi log, không bị bịa số.

Biến môi trường cần đặt (không dán key vào file):
    OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY
Tên model (có thể đổi, nên kiểm tra tên mới nhất trong tài liệu của từng hãng):
    OPENAI_MODEL (mặc định gpt-4o-mini), ANTHROPIC_MODEL (mặc định claude-haiku-5-5),
    GEMINI_MODEL (mặc định gemini-2.5-flash)

Các bước chạy:
    python auto_pipeline_llm_eval_v2.py make-tests       # sinh expected từ code gốc
    python auto_pipeline_llm_eval_v2.py run              # tiêm lỗi, gọi 3 API, chạy test, chấm Debug/Optimize
    python auto_pipeline_llm_eval_v2.py export-explain   # xuất bảng ẩn danh để người chấm Explain_Score
    python auto_pipeline_llm_eval_v2.py finalize rater1.csv [rater2.csv]   # gộp điểm, xuất CSV cuối
"""
import os
import re
import ast
import sys
import csv
import json
import time
import random
import argparse
import subprocess
import requests
import pandas as pd

INPUT_EXCEL = "Danh_sach_LeetCode.xlsx"
OUTPUT_CSV = "llm_code_evaluation.csv"
RAW_CSV = "llm_scores_raw.csv"
DIR_ORIG = "Dataset_Original"
DIR_BUGGY = "Dataset_Fault_Injected"
DIR_RESP = "Responses"          # phản hồi gốc của AI (minh chứng, nên up GitHub)
DIR_TESTS_IN = "tests_input"    # bạn viết: chỉ cần method + danh sách input
DIR_TESTS = "tests"             # script sinh: có thêm expected
RUNNER = "_runner.py"
LOG = "pipeline_log.txt"
TIMEOUT_S = 10
TEMPERATURE = 0

MODELS = {
    "ChatGPT": ("openai", os.getenv("OPENAI_MODEL", "gpt-4o-mini")),
    "Claude": ("anthropic", os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")),
    "Gemini": ("gemini", os.getenv("GEMINI_MODEL", "gemini-2.5-flash")),
}

for d in (DIR_ORIG, DIR_BUGGY, DIR_RESP, DIR_TESTS_IN, DIR_TESTS):
    os.makedirs(d, exist_ok=True)


def log(msg):
    print(msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


# ----------------------------------------------------------------------------
# Runner chạy code trong tiến trình con (có timeout). Code do AI sinh ra -> nên chạy trong VM/Docker.
# ----------------------------------------------------------------------------
RUNNER_SRC = r'''
import sys, json, time, copy
sys.setrecursionlimit(10000)
code_path, spec_path = sys.argv[1], sys.argv[2]
spec = json.load(open(spec_path, encoding="utf-8"))
PRE = ("from typing import *\nimport collections, heapq, bisect, math, itertools, functools\n"
       "from collections import *\nfrom functools import *\nfrom heapq import *\n"
       "from bisect import *\nfrom itertools import *\nfrom math import *\nfrom json import loads\nclass ListNode:\n    def __init__(self, val=0, next=None): self.val, self.next = val, next\nclass TreeNode:\n    def __init__(self, val=0, left=None, right=None): self.val, self.left, self.right = val, left, right\n")
t0 = time.perf_counter()
res = {"outputs": [], "error": None, "time": None}
try:
    ns = {"__name__": "solution"}
    exec(PRE, ns)
    exec(compile(open(code_path, encoding="utf-8").read(), code_path, "exec"), ns)
    sol = ns["Solution"]()
    fn = getattr(sol, spec["method"])
    for args in spec["inputs"]:
        try:
            out = fn(*copy.deepcopy(args))
            res["outputs"].append(json.loads(json.dumps(out, default=repr)))
        except Exception as e:
            res["outputs"].append({"__error__": type(e).__name__})
except BaseException as e:
    res["error"] = type(e).__name__ + ": " + str(e)[:200]
res["time"] = time.perf_counter() - t0
print(json.dumps(res))
'''


def write_runner():
    with open(RUNNER, "w", encoding="utf-8") as f:
        f.write(RUNNER_SRC)


def run_code(code_path, spec_path):
    try:
        p = subprocess.run([sys.executable, RUNNER, code_path, spec_path],
                           capture_output=True, text=True, timeout=TIMEOUT_S)
        return json.loads(p.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        return {"outputs": [], "error": "timeout", "time": None}
    except Exception as e:
        return {"outputs": [], "error": "runner_failure: " + type(e).__name__, "time": None}


def same(out, expected, mode):
    if mode == "sorted" and isinstance(out, list) and isinstance(expected, list):
        try:
            return sorted(out) == sorted(expected)
        except TypeError:
            return False
    return out == expected


def run_tests(code_path, spec, repeat=3):
    """Trả về (passed, total, runtime_min). Runtime tính cả thời gian nạp module."""
    tmp = "_spec_tmp.json"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"method": spec["method"], "inputs": spec["inputs"]}, f)
    total = len(spec["inputs"])
    best, passed = None, 0
    for _ in range(repeat):
        r = run_code(code_path, tmp)
        outs = r["outputs"]
        passed = sum(1 for o, e in zip(outs, spec["expected"]) if same(o, e, spec.get("compare", "exact")))
        if r["time"] is not None:
            best = r["time"] if best is None else min(best, r["time"])
        if passed < total:
            break  # sai thì không cần đo thời gian
    return passed, total, best


# ----------------------------------------------------------------------------
# Tiêm lỗi (có kiểm chứng: lỗi phải thực sự làm hỏng / làm chậm code)
# ----------------------------------------------------------------------------
def replace_nth(s, old, new, n):
    idx = -1
    for _ in range(n + 1):
        idx = s.find(old, idx + 1)
        if idx < 0:
            return None
    return s[:idx] + new + s[idx + len(old):]


def inject_fault(code, issue_type, spec, orig_time):
    """Trả về (buggy_code, ghi_chú) hoặc (None, lý_do) nếu không tạo được lỗi hợp lệ."""
    if issue_type == "Syntax Error":
        lines = code.splitlines()
        for i, line in enumerate(lines):
            s = line.rstrip()
            if s.endswith(":") and not s.lstrip().startswith("#"):
                cand = lines[:i] + [s[:-1]] + lines[i + 1:]
                text = "\n".join(cand)
                try:
                    ast.parse(text)
                except SyntaxError:
                    return text, "xóa dấu ':' dòng %d" % (i + 1)
        return None, "không tìm được dòng để xóa ':'"

    if issue_type == "Logic Error":
        muts = [(" == ", " != "), (" < ", " <= "), (" > ", " >= "), (" <= ", " < "), (" >= ", " > "),
                (" + 1", " - 1"), (" - 1", " + 1"), (" + ", " - "), (" - ", " + "), (" * ", " + "),
                (" // ", " % "), (" and ", " or "), (" or ", " and "), ("range(1", "range(0"),
                ("return True", "return False"), ("return False", "return True"), (" in ", " not in ")]
        for old, new in muts:
            for n in range(3):
                text = replace_nth(code, old, new, n)
                if text is None:
                    break
                try:
                    ast.parse(text)
                except SyntaxError:
                    continue
                with open("_cand.py", "w", encoding="utf-8") as f:
                    f.write(text)
                passed, total, _ = run_tests("_cand.py", spec, repeat=1)
                if passed < total:
                    return text, "đổi '%s'->'%s' (lần xuất hiện %d)" % (old.strip(), new.strip(), n + 1)
        return None, "không có đột biến nào làm test thất bại"

    # Suboptimal Code: thêm vòng lặp O(n^2) thừa chạy ở mức module (được tính vào thời gian chạy)
    overhead = ("def _slow_helper(n=400):\n    total = 0\n    for i in range(n):\n"
                "        for j in range(n):\n            total += (i * j) % 7\n    return total\n_slow_helper()\n\n")
    text = overhead + code
    with open("_cand.py", "w", encoding="utf-8") as f:
        f.write(text)
    passed, total, t = run_tests("_cand.py", spec, repeat=3)
    if passed < total:
        return None, "code sau khi chèn overhead bị sai"
    return text, "chèn _slow_helper; thời gian x%.2f so với gốc" % (t / orig_time if orig_time else 0)


# ----------------------------------------------------------------------------
# Gọi API chính chủ
# ----------------------------------------------------------------------------
def call_llm(provider, model, prompt, retries=4):
    for attempt in range(retries):
        try:
            if provider == "openai":
                r = requests.post("https://api.openai.com/v1/chat/completions",
                                  headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
                                  json={"model": model, "temperature": TEMPERATURE,
                                        "messages": [{"role": "user", "content": prompt}]}, timeout=120)
                if r.status_code == 200:
                    return r.json()["choices"][0]["message"]["content"]
            elif provider == "anthropic":
                r = requests.post("https://api.anthropic.com/v1/messages",
                                  headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                                           "anthropic-version": "2023-06-01"},
                                  json={"model": model, "max_tokens": 4096, "temperature": TEMPERATURE,
                                        "messages": [{"role": "user", "content": prompt}]}, timeout=120)
                if r.status_code == 200:
                    return "".join(b.get("text", "") for b in r.json()["content"])
            else:
                r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model,
                                  headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "generationConfig": {"temperature": TEMPERATURE}}, timeout=120)
                if r.status_code == 200:
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            if r.status_code in (429, 500, 502, 503, 529):
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError("%s HTTP %s: %s" % (provider, r.status_code, r.text[:200]))
        except (requests.RequestException, KeyError) as e:
            if attempt == retries - 1:
                raise RuntimeError("%s lỗi: %s" % (provider, type(e).__name__))
            time.sleep(2 ** attempt * 2)
    raise RuntimeError("%s: hết số lần thử" % provider)


def extract_code(resp):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", resp, re.DOTALL | re.IGNORECASE)
    return max(blocks, key=len).strip() if blocks else ""


# ----------------------------------------------------------------------------
# Chấm điểm khách quan bằng test case
# ----------------------------------------------------------------------------
def debug_score(code, passed, total):
    if not code:
        return 1
    try:
        ast.parse(code)
    except SyntaxError:
        return 1
    rate = passed / total if total else 0
    if rate == 1:
        return 5
    if rate >= 0.75:
        return 4
    if rate >= 0.5:
        return 3
    if rate > 0:
        return 2
    return 1


def optimize_score(code, passed, total, runtime, ref_runtime):
    if not code or passed < total or runtime is None or not ref_runtime:
        return 1  # code chưa đúng thì không có giá trị tối ưu
    ratio = runtime / ref_runtime
    s = 5 if ratio <= 1.1 else 4 if ratio <= 1.5 else 3 if ratio <= 2 else 2 if ratio <= 5 else 1
    if "_slow_helper" in code:
        s = min(s, 2)
    return s


def normalize_topic(raw):
    t = str(raw)
    if "Dynamic Programming" in t:
        return "Dynamic Programming"
    if any(k in t for k in ("Graph", "Backtracking", "Depth-First", "Breadth-First")):
        return "Graph/Backtracking"
    if "Tree" in t or "Linked List" in t:
        return "Linked List/Tree"
    if "Binary Search" in t or "Sorting" in t:
        return "Sorting/Searching"
    if "Math" in t or "Bit" in t:
        return "Math/Bit"
    return "Array/String"


def get_original(row, pid):
    path = os.path.join(DIR_ORIG, pid + ".py")
    if not os.path.exists(path):
        url = str(row["Link_code"]).replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        with open(path, "w", encoding="utf-8") as f:
            f.write(r.text)
    return path


# ----------------------------------------------------------------------------
# Các stage
# ----------------------------------------------------------------------------
def stage_make_tests():
    write_runner()
    df = pd.read_excel(INPUT_EXCEL)
    for _, row in df.iterrows():
        pid = "P%03d" % int(row["STT"])
        src = os.path.join(DIR_TESTS_IN, pid + ".json")
        if not os.path.exists(src):
            log("[make-tests] %s: thiếu %s -> bỏ qua" % (pid, src))
            continue
        spec = json.load(open(src, encoding="utf-8"))
        r = run_code(get_original(row, pid), src)
        if r["error"] or any(isinstance(o, dict) and "__error__" in o for o in r["outputs"]):
            log("[make-tests] %s: code gốc lỗi khi chạy (%s) -> bỏ qua" % (pid, r["error"]))
            continue
        spec["expected"] = r["outputs"]
        json.dump(spec, open(os.path.join(DIR_TESTS, pid + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        log("[make-tests] %s: OK (%d test)" % (pid, len(spec["inputs"])))


def stage_run():
    write_runner()
    missing = []
    if missing:
        sys.exit("Thiếu biến môi trường: %s. Pipeline v2 không chạy với dữ liệu giả." % ", ".join(missing))
    df = pd.read_excel(INPUT_EXCEL)
    cycle = ["Syntax Error", "Logic Error", "Suboptimal Code"]
    rows = []
    for idx, row in df.iterrows():
        pid = "P%03d" % int(row["STT"])
        tpath = os.path.join(DIR_TESTS, pid + ".json")
        if not os.path.exists(tpath):
            log("[run] %s: chưa có test -> bỏ qua" % pid)
            continue
        spec = json.load(open(tpath, encoding="utf-8"))
        try:
            opath = get_original(row, pid)
        except Exception as e:
            log("[run] %s: không tải được code gốc (%s) -> bỏ qua" % (pid, type(e).__name__))
            continue
        passed0, total0, ref_t = run_tests(opath, spec)
        if passed0 < total0 or not ref_t:
            log("[run] %s: code gốc không qua test của chính nó -> bỏ qua" % pid)
            continue

        issue = cycle[idx % 3]
        buggy, note = inject_fault(open(opath, encoding="utf-8").read(), issue, spec, ref_t)
        if buggy is None:
            log("[run] %s (%s): %s -> bỏ qua" % (pid, issue, note))
            continue
        bpath = os.path.join(DIR_BUGGY, "%s_%s.py" % (pid, issue.replace(" ", "_")))
        open(bpath, "w", encoding="utf-8").write(buggy)
        loc = len([l for l in buggy.splitlines() if l.strip()])

        prompt = ("Đoạn code Python dưới đây (bài LeetCode \"%s\") có thể chứa lỗi cú pháp, lỗi logic hoặc "
                  "chưa tối ưu. Hãy tìm và sửa lỗi, giải thích nguyên nhân, và tối ưu độ phức tạp nếu có thể. "
                  "Giữ nguyên class Solution và tên phương thức. Trả về toàn bộ code đã sửa trong MỘT khối "
                  "```python.\n```python\n%s\n```" % (row["Ten_bai"], buggy))

        for label, (provider, model) in MODELS.items():
            rpath = os.path.join(DIR_RESP, "%s_%s.json" % (pid, label))
            if os.path.exists(rpath):
                resp = json.load(open(rpath, encoding="utf-8"))["response"]
            else:
                try:
                    resp = call_llm(provider, model, prompt)
                except Exception as e:
                    log("[run] %s/%s: %s -> bỏ qua mẫu này" % (pid, label, e))
                    continue
                json.dump({"problem": pid, "label": label, "provider": provider, "model": model,
                           "temperature": TEMPERATURE, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                           "prompt": prompt, "response": resp},
                          open(rpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                time.sleep(1)
            code = extract_code(resp)
            cpath = os.path.join(DIR_RESP, "%s_%s_fixed.py" % (pid, label))
            open(cpath, "w", encoding="utf-8").write(code)
            passed, total, t = run_tests(cpath, spec) if code else (0, len(spec["inputs"]), None)
            rows.append({
                "Problem_ID": pid, "Language": "Python", "Difficulty": str(row["Do_kho"]).strip(),
                "Topic": normalize_topic(row["Chu_de"]), "Issue_Type": issue, "LOC": loc, "AI_Model": label,
                "Model_Version": model, "Debug_Score": debug_score(code, passed, total),
                "Optimize_Score": optimize_score(code, passed, total, t, ref_t),
                "Tests_Passed": passed, "Tests_Total": total,
                "Runtime_Ratio": round(t / ref_t, 3) if t and ref_t else "",
            })
        log("[run] %s xong (%s)" % (pid, note))
    pd.DataFrame(rows).to_csv(RAW_CSV, index=False, encoding="utf-8-sig")
    log("Đã ghi %d mẫu vào %s (Explain_Score chưa có)" % (len(rows), RAW_CSV))


RUBRIC = """Rubric Explain_Score (chấm mù: không biết phản hồi của mô hình nào)
1 = không giải thích / giải thích sai hoàn toàn
2 = có giải thích nhưng mơ hồ hoặc sai ý chính
3 = chỉ nói đã sửa gì, không nêu nguyên nhân
4 = nêu đúng nguyên nhân lỗi và vì sao cách sửa đúng
5 = như mức 4 và phân tích thêm độ phức tạp / trường hợp biên
"""


def stage_export_explain():
    df = pd.read_csv(RAW_CSV)
    rng = random.Random(42)
    ids = list(range(len(df)))
    rng.shuffle(ids)
    blind, key = [], []
    for sid, (_, r) in zip(ids, df.iterrows()):
        resp = json.load(open(os.path.join(DIR_RESP, "%s_%s.json" % (r.Problem_ID, r.AI_Model)), encoding="utf-8"))["response"]
        blind.append({"Sample_ID": "S%03d" % sid, "Response_Text": resp, "Explain_Score": ""})
        key.append({"Sample_ID": "S%03d" % sid, "Problem_ID": r.Problem_ID, "AI_Model": r.AI_Model})
    pd.DataFrame(blind).sort_values("Sample_ID").to_csv("explain_to_rate.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(key).to_csv("explain_key.csv", index=False)
    open("explain_rubric.txt", "w", encoding="utf-8").write(RUBRIC)
    print("Đã xuất explain_to_rate.csv (gửi người chấm), explain_key.csv (giữ lại), explain_rubric.txt")
    print("Khuyến nghị: 2 người chấm độc lập, sau đó tính hệ số Cohen's kappa để đưa vào bài báo.")


def stage_finalize(rater_files):
    raw = pd.read_csv(RAW_CSV)
    key = pd.read_csv("explain_key.csv")
    scores = None
    for i, fpath in enumerate(rater_files):
        s = pd.read_csv(fpath)[["Sample_ID", "Explain_Score"]].rename(columns={"Explain_Score": "r%d" % i})
        scores = s if scores is None else scores.merge(s, on="Sample_ID")
    rc = [c for c in scores.columns if c.startswith("r")]
    if scores[rc].isna().any().any():
        sys.exit("Còn ô Explain_Score bị trống trong file chấm điểm.")
    scores["Explain_Score"] = (scores[rc].mean(axis=1) + 1e-9).round().astype(int)  # làm tròn nửa lên
    m = key.merge(scores[["Sample_ID", "Explain_Score"]], on="Sample_ID")
    out = raw.merge(m[["Problem_ID", "AI_Model", "Explain_Score"]], on=["Problem_ID", "AI_Model"])
    out["Overall_Result"] = ((out.Debug_Score + out.Explain_Score + out.Optimize_Score) >= 12).map(
        {True: "Effective", False: "Ineffective"})
    cols = ["Problem_ID", "Language", "Difficulty", "Topic", "Issue_Type", "LOC", "AI_Model", "Debug_Score",
            "Explain_Score", "Optimize_Score", "Overall_Result", "Model_Version", "Tests_Passed", "Tests_Total",
            "Runtime_Ratio"]
    out[cols].to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    print("Đã xuất %d dòng ra %s" % (len(out), OUTPUT_CSV))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["make-tests", "run", "export-explain", "finalize"])
    ap.add_argument("raters", nargs="*")
    a = ap.parse_args()
    {"make-tests": stage_make_tests, "run": stage_run, "export-explain": stage_export_explain}.get(
        a.stage, lambda: stage_finalize(a.raters))()
