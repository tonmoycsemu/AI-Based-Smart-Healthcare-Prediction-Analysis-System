# Model Training and Evaluation Report

Generated: 2026-11-28T07:03:47  |  scikit-learn 1.9.1  |  seed 42

## Data cleaning decisions

- Diabetes: removed 0 duplicate rows.
- Diabetes: zero values treated as missing (imputed with the training-set median inside the pipeline): {'Glucose': 5, 'BloodPressure': 35, 'SkinThickness': 227, 'Insulin': 374, 'BMI': 11}.
- Heart: removed 0 duplicate rows.
- Heart: '?' markers converted to missing values {'ca': 4, 'thal': 2}; 'ca' imputed with the median and 'thal' with the most frequent category inside the pipeline.
- Heart: target 'num' (0-4) converted to binary: 0 = no disease, 1-4 = disease present.
- Parkinson's: removed 0 duplicate recordings; no missing values found.
- Parkinson's: 195 recordings from 32 subject IDs; the train/test split and cross-validation are grouped by subject so no person appears in both sets.

## Diabetes

- Rows: 768, features: 8, class distribution: {'0': 500, '1': 268} (positive rate 34.9%)
- Missing values after cleaning (imputed in pipeline): none
- IQR outliers per feature: {'Pregnancies': 4, 'Glucose': 5, 'BloodPressure': 45, 'SkinThickness': 1, 'Insulin': 34, 'BMI': 19, 'DiabetesPedigreeFunction': 29, 'Age': 9}. Outliers flagged with the 1.5*IQR rule were kept: they are plausible measurements, the datasets are small, and scaling/tree models are robust to them.
- Split: Stratified 80:20 split (random_state=42); 5-fold stratified CV on the training set. (train 614, test 154)

| Algorithm | CV F1 (mean±sd) | CV Recall | CV ROC-AUC | Test Acc | Test Prec | Test Recall | Test F1 | Test ROC-AUC | Selection | Active |
|---|---|---|---|---|---|---|---|---|---|---|
| Logistic Regression | 0.682±0.017 | 0.720 | 0.845 | 0.708 | 0.571 | 0.667 | 0.615 | 0.810 | 0.741 |  |
| Random Forest | 0.702±0.017 | 0.776 | 0.841 | 0.727 | 0.583 | 0.778 | 0.667 | 0.815 | 0.764 | Yes |
| Support Vector Machine | 0.690±0.029 | 0.762 | 0.837 | 0.747 | 0.660 | 0.574 | 0.614 | 0.814 | 0.749 |  |
| Decision Tree | 0.661±0.019 | 0.790 | 0.771 | 0.727 | 0.611 | 0.611 | 0.611 | 0.771 | 0.731 |  |
| Majority-class baseline | - | - | - | 0.649 | 0.000 | 0.000 | 0.000 | 0.500 | - | |

**Selection rationale:** Random Forest was selected because it achieved the highest selection score (0.764) = mean of cross-validated F1 (0.702), recall (0.776) and ROC-AUC (0.841) minus 0.5 x CV F1 standard deviation (0.017). Selection used only the training data; the test set was used once for the final report.

Feature-selection analysis: `reports/feature_selection_diabetes.csv`. All dataset features are kept as model inputs (the forms require them); for Parkinson's, SelectKBest is tuned inside the pipeline (k = 8, 12 or all).

## Heart Disease

- Rows: 303, features: 13, class distribution: {'0': 164, '1': 139} (positive rate 45.9%)
- Missing values after cleaning (imputed in pipeline): {'ca': 4, 'thal': 2}
- IQR outliers per feature: {'cp': 23, 'trestbps': 9, 'chol': 5, 'fbs': 45, 'thalach': 1, 'oldpeak': 5, 'ca': 20}. Outliers flagged with the 1.5*IQR rule were kept: they are plausible measurements, the datasets are small, and scaling/tree models are robust to them.
- Split: Stratified 80:20 split (random_state=42); 5-fold stratified CV on the training set. (train 242, test 61)

| Algorithm | CV F1 (mean±sd) | CV Recall | CV ROC-AUC | Test Acc | Test Prec | Test Recall | Test F1 | Test ROC-AUC | Selection | Active |
|---|---|---|---|---|---|---|---|---|---|---|
| Logistic Regression | 0.844±0.026 | 0.828 | 0.908 | 0.869 | 0.812 | 0.929 | 0.867 | 0.958 | 0.847 | Yes |
| Random Forest | 0.806±0.045 | 0.783 | 0.900 | 0.885 | 0.839 | 0.929 | 0.881 | 0.959 | 0.807 |  |
| Support Vector Machine | 0.836±0.026 | 0.765 | 0.904 | 0.885 | 0.839 | 0.929 | 0.881 | 0.960 | 0.822 |  |
| Decision Tree | 0.773±0.057 | 0.783 | 0.846 | 0.869 | 0.857 | 0.857 | 0.857 | 0.871 | 0.772 |  |
| Majority-class baseline | - | - | - | 0.541 | 0.000 | 0.000 | 0.000 | 0.500 | - | |

**Selection rationale:** Logistic Regression was selected because it achieved the highest selection score (0.847) = mean of cross-validated F1 (0.844), recall (0.828) and ROC-AUC (0.908) minus 0.5 x CV F1 standard deviation (0.026). Selection used only the training data; the test set was used once for the final report.

Feature-selection analysis: `reports/feature_selection_heart.csv`. All dataset features are kept as model inputs (the forms require them); for Parkinson's, SelectKBest is tuned inside the pipeline (k = 8, 12 or all).

## Parkinson's Disease

- Rows: 195, features: 22, class distribution: {'0': 48, '1': 147} (positive rate 75.4%)
- Missing values after cleaning (imputed in pipeline): none
- IQR outliers per feature: {'MDVP:Fhi(Hz)': 11, 'MDVP:Flo(Hz)': 9, 'MDVP:Jitter(%)': 14, 'MDVP:Jitter(Abs)': 7, 'MDVP:RAP': 14, 'MDVP:PPQ': 15, 'Jitter:DDP': 14, 'MDVP:Shimmer': 8, 'MDVP:Shimmer(dB)': 10, 'Shimmer:APQ3': 6, 'Shimmer:APQ5': 13, 'MDVP:APQ': 12, 'Shimmer:DDA': 6, 'NHR': 19, 'HNR': 3, 'spread1': 4, 'spread2': 2, 'D2': 1, 'PPE': 5}. Outliers flagged with the 1.5*IQR rule were kept: they are plausible measurements, the datasets are small, and scaling/tree models are robust to them.
- Split: Subject-wise stratified split: 26 subjects for training, 6 different subjects for testing; 5-fold stratified group CV on the training set. (train 158, test 37)

| Algorithm | CV F1 (mean±sd) | CV Recall | CV ROC-AUC | Test Acc | Test Prec | Test Recall | Test F1 | Test ROC-AUC | Selection | Active |
|---|---|---|---|---|---|---|---|---|---|---|
| Logistic Regression | 0.859±0.115 | 0.900 | 0.804 | 0.838 | 0.838 | 1.000 | 0.912 | 0.876 | 0.797 |  |
| Random Forest | 0.861±0.092 | 0.892 | 0.801 | 0.838 | 0.838 | 1.000 | 0.912 | 0.823 | 0.805 |  |
| Support Vector Machine | 0.881±0.064 | 0.933 | 0.796 | 0.838 | 0.838 | 1.000 | 0.912 | 0.823 | 0.838 | Yes |
| Decision Tree | 0.881±0.074 | 0.873 | 0.785 | 0.730 | 0.839 | 0.839 | 0.839 | 0.505 | 0.810 |  |
| Majority-class baseline | - | - | - | 0.838 | 0.838 | 1.000 | 0.912 | 0.500 | - | |

**Selection rationale:** Support Vector Machine was selected because it achieved the highest selection score (0.838) = mean of cross-validated F1 (0.881), recall (0.933) and ROC-AUC (0.796) minus 0.5 x CV F1 standard deviation (0.064). Selection used only the training data; the test set was used once for the final report.

Feature-selection analysis: `reports/feature_selection_parkinson.csv`. All dataset features are kept as model inputs (the forms require them); for Parkinson's, SelectKBest is tuned inside the pipeline (k = 8, 12 or all).

## Limitations

- Small datasets (768, 303 and 195 rows) give unstable estimates; see the CV standard deviations.
- Pima data covers only female patients of Pima Indian heritage aged 21+; Cleveland data comes from one clinic; Parkinson's data has 32 subject IDs (the documentation states 31 people).
- Probabilities are not clinically calibrated risk estimates.
- Feature importance describes the model, not causation.