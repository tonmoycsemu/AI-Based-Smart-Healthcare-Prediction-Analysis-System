"""Form-field definitions for the three prediction modules (Tables 3.3 - 3.5 of the SRS).

Each field records the exact dataset column, a readable label, unit, help text,
validation range and, for categorical fields, the mapping from readable labels to
the dataset codes (FR-HRT-02, FR-HRT-03).
"""
from __future__ import annotations

DIABETES_FIELDS = [
    {"name": "Pregnancies", "label": "Pregnancies", "kind": "int", "unit": "count", "min": 0, "max": 20,
     "group": "Personal", "help": "Number of times pregnant (enter 0 if never or not applicable)."},
    {"name": "Age", "label": "Age", "kind": "int", "unit": "years", "min": 1, "max": 120, "group": "Personal",
     "help": "Age in years. The training data only contains people aged 21 to 81."},
    {"name": "BMI", "label": "Body mass index", "kind": "float", "unit": "kg/m²", "min": 10.0, "max": 70.0,
     "step": 0.1, "zero_invalid": True, "group": "Personal",
     "help": "Weight in kg divided by the square of height in metres. Allowed range 10 - 70."},
    {"name": "DiabetesPedigreeFunction", "label": "Diabetes pedigree function", "kind": "float", "unit": "score",
     "min": 0.0, "max": 2.5, "step": 0.001, "fmt": "%.3f", "group": "Personal",
     "help": "Score that summarises diabetes history in relatives (0.08 - 2.42 in the dataset)."},
    {"name": "Glucose", "label": "Plasma glucose", "kind": "float", "unit": "mg/dL", "min": 1, "max": 300,
     "step": 1.0, "zero_invalid": True, "group": "Clinical measurements",
     "help": "Plasma glucose 2 hours after an oral glucose tolerance test. 0 is not a valid value."},
    {"name": "BloodPressure", "label": "Diastolic blood pressure", "kind": "float", "unit": "mm Hg",
     "min": 1, "max": 200, "step": 1.0, "zero_invalid": True, "group": "Clinical measurements",
     "help": "Diastolic (lower) blood pressure. 0 is not a valid value."},
    {"name": "SkinThickness", "label": "Triceps skin-fold thickness", "kind": "float", "unit": "mm",
     "min": 0, "max": 100, "step": 1.0, "allow_unknown": True, "group": "Clinical measurements",
     "help": "Triceps skin-fold thickness. Tick 'Unknown' if it was not measured; the training median is used."},
    {"name": "Insulin", "label": "2-hour serum insulin", "kind": "float", "unit": "µU/mL", "min": 0, "max": 900,
     "step": 1.0, "allow_unknown": True, "group": "Clinical measurements",
     "help": "2-hour serum insulin. Tick 'Unknown' if it was not measured; the training median is used."},
]

HEART_FIELDS = [
    {"name": "age", "label": "Age", "kind": "int", "unit": "years", "min": 1, "max": 120, "group": "Personal",
     "help": "Age in years (29 - 77 in the Cleveland data)."},
    {"name": "sex", "label": "Sex", "kind": "select", "group": "Personal",
     "options": {"Female": 0, "Male": 1}, "help": "Biological sex as recorded in the dataset."},
    {"name": "cp", "label": "Chest-pain type", "kind": "select", "group": "Symptoms",
     "options": {"Typical angina": 1, "Atypical angina": 2, "Non-anginal pain": 3, "Asymptomatic": 4},
     "help": "Type of chest pain experienced."},
    {"name": "exang", "label": "Exercise-induced angina", "kind": "select", "group": "Symptoms",
     "options": {"No": 0, "Yes": 1}, "help": "Chest pain brought on by exercise."},
    {"name": "trestbps", "label": "Resting blood pressure", "kind": "float", "unit": "mm Hg", "min": 80,
     "max": 220, "step": 1.0, "group": "Measurements", "help": "Resting systolic blood pressure on admission."},
    {"name": "chol", "label": "Serum cholesterol", "kind": "float", "unit": "mg/dL", "min": 100, "max": 600,
     "step": 1.0, "group": "Measurements", "help": "Serum cholesterol."},
    {"name": "fbs", "label": "Fasting blood sugar above 120 mg/dL", "kind": "select", "group": "Measurements",
     "options": {"No": 0, "Yes": 1}, "help": "Whether fasting blood sugar is greater than 120 mg/dL."},
    {"name": "thalach", "label": "Maximum heart rate achieved", "kind": "float", "unit": "bpm", "min": 60,
     "max": 220, "step": 1.0, "group": "Exercise test", "help": "Highest heart rate reached during the exercise test."},
    {"name": "oldpeak", "label": "ST depression", "kind": "float", "unit": "mm", "min": 0.0, "max": 7.0,
     "step": 0.1, "group": "Exercise test", "help": "ST depression induced by exercise relative to rest (0 - 6.2 in the data)."},
    {"name": "slope", "label": "Slope of peak-exercise ST segment", "kind": "select", "group": "Exercise test",
     "options": {"Upsloping": 1, "Flat": 2, "Downsloping": 3}, "help": "Shape of the ST segment at peak exercise."},
    {"name": "restecg", "label": "Resting ECG result", "kind": "select", "group": "Tests",
     "options": {"Normal": 0, "ST-T wave abnormality": 1, "Left ventricular hypertrophy": 2},
     "help": "Resting electrocardiogram result."},
    {"name": "ca", "label": "Major vessels coloured by fluoroscopy", "kind": "select", "group": "Tests",
     "options": {"0": 0, "1": 1, "2": 2, "3": 3, "Unknown": None},
     "help": "Number of major vessels (0 - 3). Choose 'Unknown' if not available; the training median is used."},
    {"name": "thal", "label": "Thalassemia category", "kind": "select", "group": "Tests",
     "options": {"Normal": 3, "Fixed defect": 6, "Reversible defect": 7, "Unknown": None},
     "help": "Thallium stress-test result as coded in the dataset. 'Unknown' uses the most frequent category."},
]

_PD = [
    ("MDVP:Fo(Hz)", "Average vocal fundamental frequency", "Hz", "Fundamental frequency"),
    ("MDVP:Fhi(Hz)", "Maximum vocal fundamental frequency", "Hz", "Fundamental frequency"),
    ("MDVP:Flo(Hz)", "Minimum vocal fundamental frequency", "Hz", "Fundamental frequency"),
    ("MDVP:Jitter(%)", "Jitter (%)", "%", "Jitter"),
    ("MDVP:Jitter(Abs)", "Absolute jitter", "s", "Jitter"),
    ("MDVP:RAP", "Relative average perturbation", "", "Jitter"),
    ("MDVP:PPQ", "Five-point period perturbation quotient", "", "Jitter"),
    ("Jitter:DDP", "Average absolute difference of differences of periods", "", "Jitter"),
    ("MDVP:Shimmer", "Local shimmer", "", "Shimmer"),
    ("MDVP:Shimmer(dB)", "Local shimmer in decibels", "dB", "Shimmer"),
    ("Shimmer:APQ3", "Three-point amplitude perturbation quotient", "", "Shimmer"),
    ("Shimmer:APQ5", "Five-point amplitude perturbation quotient", "", "Shimmer"),
    ("MDVP:APQ", "Eleven-point amplitude perturbation quotient", "", "Shimmer"),
    ("Shimmer:DDA", "Average absolute difference between consecutive amplitude differences", "", "Shimmer"),
    ("NHR", "Noise-to-harmonics ratio", "", "Noise ratios"),
    ("HNR", "Harmonics-to-noise ratio", "dB", "Noise ratios"),
    ("RPDE", "Recurrence period density entropy", "", "Nonlinear measures"),
    ("DFA", "Detrended fluctuation analysis exponent", "", "Nonlinear measures"),
    ("spread1", "Nonlinear fundamental-frequency variation 1", "", "Nonlinear measures"),
    ("spread2", "Nonlinear fundamental-frequency variation 2", "", "Nonlinear measures"),
    ("D2", "Correlation dimension", "", "Nonlinear measures"),
    ("PPE", "Pitch period entropy", "", "Nonlinear measures"),
]

PARKINSON_FIELDS = [
    {"name": n, "label": n, "kind": "float", "unit": "" if "(" in n else u, "group": g, "step": 1e-6, "fmt": "%.6f",
     "min": -50.0 if n == "spread1" else 0.0, "max": 1000.0, "strictly_positive": n != "spread1",
     "range_warning": True, "help": f"{d}. Use a value measured with the same method as the UCI dataset."}
    for n, d, u, g in _PD
]
for f in PARKINSON_FIELDS:
    if f["name"] in ("MDVP:Fo(Hz)", "MDVP:Fhi(Hz)", "MDVP:Flo(Hz)", "HNR"):
        f["step"], f["fmt"] = 0.001, "%.3f"

FIELDS = {"diabetes": DIABETES_FIELDS, "heart": HEART_FIELDS, "parkinson": PARKINSON_FIELDS}


def field_map(disease: str) -> dict:
    return {f["name"]: f for f in FIELDS[disease]}


def display_value(disease: str, name: str, value) -> str:
    """Readable form of a stored input value (maps categorical codes back to labels)."""
    spec = field_map(disease).get(name)
    if value is None:
        return "Unknown"
    if spec and spec["kind"] == "select":
        for label, code in spec["options"].items():
            if code is not None and float(code) == float(value):
                return label
    if spec and spec["kind"] == "int":
        return f"{int(round(float(value)))}"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def label_of(disease: str, name: str) -> str:
    spec = field_map(disease).get(name)
    if not spec:
        return name
    unit = spec.get("unit")
    return f"{spec['label']} ({unit})" if unit and spec["kind"] != "select" else spec["label"]
