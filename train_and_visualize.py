import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

# 1. Đọc dữ liệu thực nghiệm (300 mẫu)
df = pd.read_csv("llm_code_evaluation.csv")
X = df[["Difficulty", "Topic", "Issue_Type", "LOC", "AI_Model"]]
y = (df["Overall_Result"] == "Effective").astype(int)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# 2. Tiền xử lý & Huấn luyện 3 mô hình Học máy
preprocessor = ColumnTransformer([
    ("cat", OneHotEncoder(handle_unknown="ignore"), ["Difficulty", "Topic", "Issue_Type", "AI_Model"]),
    ("num", StandardScaler(), ["LOC"])
])

models = {
    "Random Forest": RandomForestClassifier(n_estimators=100, random_state=42),
    "SVM": SVC(kernel="rbf", random_state=42),
    "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42)
}

results = []
best_cm = None

for name, clf in models.items():
    pipe = Pipeline([("prep", preprocessor), ("clf", clf)])
    pipe.fit(X_train, y_train)
    y_pred = pipe.predict(X_test)
    results.append({
        "Model": name,
        "Accuracy (%)": round(accuracy_score(y_test, y_pred) * 100, 2),
        "Precision (%)": round(precision_score(y_test, y_pred, zero_division=0) * 100, 2),
        "Recall (%)": round(recall_score(y_test, y_pred, zero_division=0) * 100, 2),
        "F1-Score (%)": round(f1_score(y_test, y_pred, zero_division=0) * 100, 2)
    })
    if name == "SVM":
        best_cm = confusion_matrix(y_test, y_pred)

print("=== KẾT QUẢ ĐÁNH GIÁ 3 MÔ HÌNH HỌC MÁY (TẬP TEST 20%) ===")
print(pd.DataFrame(results).to_string(index=False))

# 3. Xuất Hình 1: Ma trận nhầm lẫn của mô hình SVM (Accuracy 80.00%)
plt.figure(figsize=(6, 5))
sns.heatmap(
    best_cm, annot=True, fmt="d", cmap="Blues",
    xticklabels=["Ineffective", "Effective"],
    yticklabels=["Ineffective", "Effective"]
)
plt.title("Confusion Matrix - Support Vector Machine (SVM)")
plt.xlabel("Predicted Label")
plt.ylabel("True Label")
plt.tight_layout()
plt.savefig("fig_confusion_matrix_svm.png", dpi=300)
plt.close()

# 4. Xuất Hình 2: Biểu đồ so sánh điểm trung bình 3 tiêu chí theo AI Model
mean_scores = df.groupby("AI_Model")[["Debug_Score", "Explain_Score", "Optimize_Score"]].mean()
ax = mean_scores.plot(kind="bar", figsize=(8, 5), rot=0, width=0.7)
plt.title("Average Evaluation Scores by LLM Model")
plt.ylabel("Mean Score (1 - 5)")
plt.ylim(0, 5.5)
plt.legend(["Debug Score", "Explain Score", "Optimize Score"])
for container in ax.containers:
    ax.bar_label(container, fmt="%.2f", fontsize=9)
plt.tight_layout()
plt.savefig("fig_llm_comparison.png", dpi=300)
plt.close()

print("\nĐã xuất thành công 2 biểu đồ: fig_confusion_matrix_svm.png và fig_llm_comparison.png")
