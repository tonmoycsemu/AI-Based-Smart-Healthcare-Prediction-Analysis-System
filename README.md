# AI-Based Smart Healthcare Prediction and Analysis System

A Python (Streamlit) web application with a MySQL/MariaDB database on XAMPP. It provides three independent
machine-learning prediction modules (diabetes, heart disease, Parkinson's disease), user and administrator panels,
prediction history, interactive analytics, PDF reports and CSV export.

CSE 422 Artificial Intelligence Lab, Metropolitan University, Sylhet. Built from the project proposal and the SRS
(v1.0). **Academic prototype only: it is not a clinically validated diagnostic tool and must not be used to make
medical decisions.**

---

## 1. Requirements

| Item | Version |
|---|---|
| Python | **3.12 or newer** (3.12 / 3.13 tested) |
| XAMPP | Any recent version (MariaDB 10.4+) |
| Browser | Chrome, Edge, Safari or Firefox |

Check your Python version with `python3 --version`. If it is older than 3.12, install the latest Python from
<https://www.python.org/downloads/> (macOS installer or Windows installer).

---

## 2. Setup on macOS (step by step)

### Step 1: Start MySQL in XAMPP
1. Open **XAMPP** (`/Applications/XAMPP/manager-osx.app`).
2. Go to **Manage Servers**, select **MySQL Database**, click **Start**. Also start **Apache Web Server** if you
   want to use phpMyAdmin.

### Step 2: Create the database
Choose **one** of these:

* **phpMyAdmin:** open <http://localhost/phpmyadmin> → **Import** → choose `db/schema.sql` → **Go**.
* **Terminal:**
  ```bash
  /Applications/XAMPP/xamppfiles/bin/mysql -u root < db/schema.sql
  ```
  (add `-p` if you set a root password)

This creates the `smart_healthcare` database, all tables, the first administrator, the dataset information, the
health-awareness text, and a limited-privilege MySQL account `healthcare_app` that the app uses (it never connects
as root).

> Re-running `schema.sql` **deletes all stored data**. Back up first (see section 8).

### Step 3: Create a virtual environment and install packages
Open Terminal in the project folder:
```bash
cd path/to/AI_Smart_Healthcare_System
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 4: Check the database settings
The file `.env` already matches the account created by `schema.sql`:
```
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=healthcare_app
DB_PASSWORD=Health@App2026
DB_NAME=smart_healthcare
```
If you change the password in `schema.sql`, change it here too.

### Step 5: Train the models and load the results into MySQL
```bash
python ml/train_models.py
```
This takes about 2 to 4 minutes. It trains and compares the 12 models, saves the pipelines in `models/`, writes the
figures and `reports/model_training_report.md`, and fills the `model_metrics` table. Trained models are already
included, so if you only need to load the results into a fresh database you can run
`python ml/train_models.py --db-only` instead.

### Step 6 (optional): Add demonstration data
```bash
python scripts/seed_demo_data.py
```
Adds 10 **synthetic** users (password `Demo@1234`) with about 55 predictions spread over six months, so the admin
charts have data. Remove them with `python scripts/seed_demo_data.py --remove`.

### Step 7: Run the website
```bash
streamlit run app.py
```
Your browser opens <http://localhost:8501>.

| Role | How to sign in |
|---|---|
| Administrator | Sidebar → **Administrator sign in** → username `admin`, password `Admin@12345` (change it under **My account**) |
| User | **Create account**, then **Sign in** |

To stop the app press `Ctrl + C` in Terminal. Next time you only need: start MySQL in XAMPP →
`source venv/bin/activate` → `streamlit run app.py`.

### Windows
Same steps, with these differences: start MySQL from the XAMPP Control Panel; import the schema with phpMyAdmin or
`C:\xampp\mysql\bin\mysql.exe -u root < db\schema.sql`; activate the environment with `venv\Scripts\activate`; use
`python` instead of `python3`.

---

## 3. Features

**User panel:** registration and sign-in (username or email), bcrypt-hashed passwords, 5-attempt lockout, 30-minute
inactivity timeout; health dashboard; diabetes, heart disease and Parkinson's prediction forms with field-level
validation, "Unknown" options, range warnings and dataset example loaders; result readout with probability, model
name and disclaimer; general health-awareness information; prediction history with filters, sorting, pagination
and CSV export; PDF report for any prediction; risk-factor analysis (probability gauge, feature importance, your
values against the dataset); multi-disease summary; profile and password change; downloads; About page.

**Administrator panel:** separate sign-in and 15-minute timeout; dashboard with totals, disease-wise counts and
monthly trends; registered users (search, activate, deactivate, remove); patient records; all prediction records
with filters and disease-wise CSV export; dataset information with class distribution and editable metadata; model
performance for all 12 models with comparison charts, ROC curves and confusion-matrix heatmaps; statistics and
reports with CSV export; audit log.

**Machine learning (offline, `ml/train_models.py`):** cleaning (Pima zero values as missing, Cleveland `?` values,
duplicates, IQR outlier analysis), feature-selection analysis (correlation, Random Forest importance, SelectKBest,
RFE), stratified 80:20 split with seed 42 (subject-wise for Parkinson's), hyper-parameter tuning with 5-fold CV on
training data only, all preprocessing inside scikit-learn pipelines, majority-class baseline, and active-model
selection by cross-validated F1, recall, ROC-AUC and stability rather than accuracy.

---

## 4. Model results (held-out test set)

| Disease | Algorithm | Accuracy | Precision | Recall | F1 | ROC-AUC | Active |
|---|---|---|---|---|---|---|---|
| Diabetes | Logistic Regression | 0.708 | 0.571 | 0.667 | 0.615 | 0.810 | |
| Diabetes | Random Forest | 0.727 | 0.583 | 0.778 | 0.667 | 0.815 | Yes |
| Diabetes | Support Vector Machine | 0.747 | 0.660 | 0.574 | 0.614 | 0.814 | |
| Diabetes | Decision Tree | 0.727 | 0.611 | 0.611 | 0.611 | 0.771 | |
| Heart | Logistic Regression | 0.869 | 0.812 | 0.929 | 0.867 | 0.958 | Yes |
| Heart | Random Forest | 0.885 | 0.839 | 0.929 | 0.881 | 0.959 | |
| Heart | Support Vector Machine | 0.885 | 0.839 | 0.929 | 0.881 | 0.960 | |
| Heart | Decision Tree | 0.869 | 0.857 | 0.857 | 0.857 | 0.871 | |
| Parkinson's | Logistic Regression | 0.838 | 0.838 | 1.000 | 0.912 | 0.876 | |
| Parkinson's | Random Forest | 0.838 | 0.838 | 1.000 | 0.912 | 0.823 | |
| Parkinson's | Support Vector Machine | 0.838 | 0.838 | 1.000 | 0.912 | 0.823 | Yes |
| Parkinson's | Decision Tree | 0.730 | 0.839 | 0.839 | 0.839 | 0.505 | |

Majority-class baseline accuracy: diabetes 0.649, heart 0.541, Parkinson's 0.838.

Notes for the report:
* The active model is chosen from **cross-validation on the training data**, so it is not always the model with the
  best test score (for example, Logistic Regression is active for heart disease although Random Forest and SVM score
  slightly higher on the 61-row test set). This keeps the test set unbiased.
* The **Parkinson's test set** is subject-wise: 37 recordings from 6 people, only one of whom is healthy. Every model
  except the Decision Tree predicted all of them as positive, so test accuracy equals the majority baseline. The
  grouped cross-validation figures (CV ROC-AUC about 0.80, see the Model performance page) are the more reliable
  estimate. This is the honest result the SRS anticipated for subject-wise splitting.

Full details: `reports/model_training_report.md`, `ml/EDA_and_Model_Evaluation.ipynb`, and the admin
**Model performance** page.

---

## 5. Project structure

```
AI_Smart_Healthcare_System/
├── app.py                     Entry point: page set-up, session checks, role-based navigation
├── config.py                  Central settings (paths, DB, timeouts, disease labels, disclaimer)
├── .env / .env.example        Database credentials (.env is git-ignored)
├── requirements.txt           Pinned dependencies
├── .streamlit/config.toml     Theme and server settings
├── pages/
│   ├── public/                Sign in, create account, administrator sign in
│   ├── user/                  Dashboard, 3 prediction forms, history, risk analysis, multi-disease, downloads, profile
│   ├── admin/                 Dashboard, users, patients, predictions, model performance, datasets, statistics, audit log, account
│   └── about.py               About and documentation
├── db/
│   ├── schema.sql             Tables, seed admin, datasets, recommendations, app DB user
│   ├── connection.py          Connection pool and parameterised query helpers
│   └── queries.py             All SQL used by the app
├── ml/
│   ├── preprocessing.py       Dataset loading and cleaning
│   ├── train_models.py        Offline training, evaluation, model selection, metric export
│   └── EDA_and_Model_Evaluation.ipynb
├── utils/                     Auth, validation, ML inference, PDF builder, charts, UI components
├── models/                    Active pipelines (+ metadata), all 12 models, metrics.json
├── data/raw/                  The three public datasets
├── reports/                   Training report, feature-selection tables, figures
├── scripts/                   create_admin.py, seed_demo_data.py
└── tests/                     pytest suite
```

---

## 6. Testing

```bash
python -m pytest -q
```
18 tests cover validation rules, saved pipelines, password hashing, generic login errors, role separation, account
lockout, deactivated accounts, record ownership and SQL-injection strings. The database tests are skipped
automatically if MySQL is not running.

---

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| "Database not reachable" page | Start MySQL in XAMPP, make sure `db/schema.sql` was imported, then click **Try again**. |
| `Access denied for user 'healthcare_app'` | The schema was not imported, or the password in `.env` differs from `schema.sql`. |
| Port 3306 already in use | Another MySQL is running. Stop it, or change the XAMPP port and `DB_PORT` in `.env`. |
| TCP connection fails on macOS | Add `DB_UNIX_SOCKET=/Applications/XAMPP/xamppfiles/var/mysql/mysql.sock` to `.env`. |
| `pip install` fails for numpy/scipy | Your Python is older than 3.12. Install Python 3.12+ and recreate the venv. |
| Model performance page is empty | Run `python ml/train_models.py --db-only`. |
| Signed out after refreshing the page | Streamlit keeps each sign-in in the browser tab's session; use the sidebar to move between pages. |
| Model warning about scikit-learn version | Run `python ml/train_models.py` to retrain with your installed version. |

Errors are written to `logs/app.log`; users only see generic messages.

---

## 8. Backup and restore

```bash
# backup
/Applications/XAMPP/xamppfiles/bin/mysqldump -u root smart_healthcare > backup.sql
# restore
/Applications/XAMPP/xamppfiles/bin/mysql -u root smart_healthcare < backup.sql
```

---

## 9. Security and privacy notes

* Passwords are salted bcrypt hashes; the admin pages never read password hashes.
* Every query is parameterised; validation runs on the server.
* Role and account status are re-checked against the database on every protected page.
* The app uses a limited MySQL account (SELECT, INSERT, UPDATE, DELETE only); credentials live in `.env`.
* User text is escaped in HTML and PDF output.
* The prototype runs over HTTP on localhost; a real deployment would need HTTPS.
* Use only public, synthetic or consented data in demonstrations.

## 10. Dataset sources

* Pima Indians Diabetes Database: <https://huggingface.co/datasets/khoaguin/pima-indians-diabetes-database>
* UCI Heart Disease (dataset 45, processed Cleveland file): <https://archive.ics.uci.edu/dataset/45/heart+disease>
* UCI Parkinsons (dataset 174): <https://archive.ics.uci.edu/dataset/174/parkinsons> (Little et al., 2008)
