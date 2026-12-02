# Đánh giá Thực nghiệm Khả năng Sửa lỗi, Giải thích và Tối ưu Mã nguồn Python của các Mô hình Ngôn ngữ Lớn (LLMs)

Kho lưu trữ này chứa mã nguồn thực nghiệm, bộ dữ liệu chuẩn hóa ($N = 55$), bộ kiểm thử đơn vị tự động (*unit tests*), phản hồi nguyên bản của các mô hình AI và dữ liệu chấm điểm phục vụ bài báo nghiên cứu khoa học.

---

## 1. Tổng quan Thực nghiệm & Bộ dữ liệu ($N = 55$)

Từ tập 100 bài toán lập trình thuật toán Python trên nền tảng LeetCode ban đầu, sau quy trình tiêm lỗi tự động (*mutation-based fault injection*) và sàng lọc bộ kiểm thử độc lập, tập dữ liệu thực nghiệm chính thức gồm **$N = 55$ bài toán** đạt chuẩn kiểm định:

* **Ba mô hình ngôn ngữ lớn (LLMs) được đánh giá:**
  * **ChatGPT** (`gpt-4o-mini`): $n = 19$ bài toán
  * **Claude** (`claude-haiku-4-5`): $n = 18$ bài toán
  * **Gemini** (`gemini-2.5-flash`): $n = 18$ bài toán
* **Ba nhóm lỗi đầu vào (`Issue_Type`):**
  * **Lỗi cú pháp (*Syntax Error*):** $n = 18$
  * **Lỗi logic (*Logic Error*):** $n = 17$
  * **Mã nguồn chưa tối ưu (*Suboptimal Code*):** $n = 20$

---

## 2. Cấu trúc Thư mục & Tệp tin

| Tên tệp / Thư mục | Mô tả chức năng |
| :--- | :--- |
| **`llm_code_evaluation.csv`** | Bảng dữ liệu kết quả tổng hợp chính thức ($N = 55$) gồm tỷ lệ qua kiểm thử (`Pass_Rate`), tỷ lệ thời gian thực thi (`Runtime_Ratio`), điểm thành phần (`Debug_Score`, `Explain_Score`, `Optimize_Score`) và phân loại hiệu quả (`Overall_Result`). |
| **`rater1_scored.csv`**<br>**`rater2_scored.csv`** | Bảng chấm điểm độc lập của hai thành viên đánh giá chất lượng giải thích (`Explain_Score`, thang 1–5) dựa trên bộ tiêu chí chuẩn. |
| **`auto_pipeline_llm_eval_v2.py`** | Mã nguồn Python tự động hóa quy trình tiêm lỗi, chạy kiểm thử đơn vị trong môi trường cô lập, đo thời gian thực thi và tổng hợp điểm số. |
| **`Dataset_Original/`** | Thư mục chứa mã nguồn tham chiếu chuẩn (đã vượt qua toàn bộ bộ kiểm thử) của các bài toán. |
| **`Dataset_Fault_Injected/`** | Thư mục chứa mã nguồn đầu vào đã được tiêm lỗi cú pháp, lỗi logic hoặc làm chậm hiệu năng. |
| **`tests/`** & **`tests_input/`** | Bộ kiểm thử đơn vị (*unit tests*) và dữ liệu đầu vào chuẩn hóa dùng để đánh giá tính đúng đắn và hiệu năng của mã nguồn sau khi LLM sửa. |
| **`Responses/`** | Chứa 110 tệp phản hồi từ 3 mô hình LLM cho 55 bài toán, gồm tệp phản hồi nguyên bản (`Pxxx_<Model>.json`) và mã nguồn đã trích xuất (`Pxxx_<Model>_fixed.py`). |
| **`Danh_sach_LeetCode.xlsx`** | Danh mục thông tin chi tiết các bài toán (mã bài, tên bài, mức độ khó, chủ đề thuật toán). |
| **`explain_rubric.txt`** | Bộ tiêu chí chấm điểm định tính (thang Likert 1–5) cho phần giải thích nguyên nhân lỗi và phân tích độ phức tạp thuật toán. |

---

## 3. Tóm tắt Kết quả Chính ($N = 55$)

* **Hiệu năng tổng thể:** Các mô hình đạt tỷ lệ xử lý hiệu quả chung (`Effective`) là **87,27%** (48/55 mẫu) và tỷ lệ vượt qua kiểm thử trung bình đạt **91,52%**.
* **So sánh giữa các mô hình:**
  * **Claude (`claude-haiku-4-5`):** Dẫn đầu về độ tin cậy kỹ thuật với tỷ lệ hiệu quả **94,44%** (17/18), tỷ lệ qua test **98,15%** và thời gian thực thi trung vị nhanh hơn bản gốc (**0,972x**).
  * **ChatGPT (`gpt-4o-mini`) & Gemini (`gemini-2.5-flash`):** Đạt tỷ lệ hiệu quả lần lượt là **84,21%** (16/19) và **83,33%** (15/18), đồng thời cùng đạt điểm tuyệt đối **5,00/5,00** ở tiêu chí chất lượng giải thích sư phạm (`Explain_Score`, kiểm định Kruskal-Wallis $H = 48,68; p < 0,0001$).

---

## 4. Hướng dẫn Tái lập Thực nghiệm (Replication)

Yêu cầu môi trường **Python 3.10+** cùng các thư viện `pandas`, `numpy`, `scipy`. Để chạy lại quy trình kiểm định và xuất bảng điểm tổng hợp từ dữ liệu có sẵn:

```bash
# 1. Chạy kiểm thử tự động và đo thời gian thực thi trên toàn bộ bộ phản hồi
python auto_pipeline_llm_eval_v2.py run

# 2. Tổng hợp điểm chấm độc lập của hai người đánh giá thành bảng kết quả cuối cùng
python auto_pipeline_llm_eval_v2.py finalize rater1_scored.csv rater2_scored.csv