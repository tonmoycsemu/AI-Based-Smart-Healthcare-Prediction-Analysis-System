-- =====================================================================
--  AI-Based Smart Healthcare Prediction and Analysis System
--  Database schema for XAMPP MariaDB 10.4+ / MySQL 8 (InnoDB, utf8mb4)
--
--  How to run (as the XAMPP root user):
--    * phpMyAdmin  -> Import -> choose this file -> Go
--    * or terminal -> /Applications/XAMPP/bin/mysql -u root < db/schema.sql
--
--  The script is safe to re-run: it drops and recreates the application
--  tables, so ALL stored data is reset. Back up first with mysqldump.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS smart_healthcare
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_healthcare;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS recommendations;
DROP TABLE IF EXISTS model_metrics;
DROP TABLE IF EXISTS datasets;
DROP TABLE IF EXISTS predictions;
DROP TABLE IF EXISTS patients;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- users: accounts and roles (users and administrators)
-- ---------------------------------------------------------------------
CREATE TABLE users (
  user_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
  full_name        VARCHAR(100) NOT NULL,
  username         VARCHAR(30)  NOT NULL,
  email            VARCHAR(120) NOT NULL,
  password_hash    VARCHAR(255) NOT NULL,
  role             ENUM('user','admin') NOT NULL DEFAULT 'user',
  status           ENUM('active','inactive') NOT NULL DEFAULT 'active',
  is_deleted       TINYINT(1) NOT NULL DEFAULT 0,
  deleted_at       DATETIME NULL,
  failed_attempts  INT UNSIGNED NOT NULL DEFAULT 0,
  locked_until     DATETIME NULL,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_login_at    DATETIME NULL,
  updated_at       DATETIME NULL,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_users_username (username),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_role_status (role, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- patients: one profile per user (assumption A-1)
-- ---------------------------------------------------------------------
CREATE TABLE patients (
  patient_id     INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id        INT UNSIGNED NOT NULL,
  date_of_birth  DATE NULL,
  gender         ENUM('Male','Female','Other') NULL,
  phone          VARCHAR(20) NULL,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME NULL,
  PRIMARY KEY (patient_id),
  UNIQUE KEY uq_patients_user (user_id),
  CONSTRAINT fk_patients_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- predictions: every prediction with all inputs
-- ---------------------------------------------------------------------
CREATE TABLE predictions (
  prediction_id  INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id        INT UNSIGNED NOT NULL,
  patient_id     INT UNSIGNED NOT NULL,
  disease        ENUM('diabetes','heart','parkinson') NOT NULL,
  input_data     JSON NOT NULL,
  result_label   TINYINT(1) NOT NULL,
  probability    DECIMAL(5,4) NULL,
  model_name     VARCHAR(60) NOT NULL,
  model_version  VARCHAR(30) NOT NULL,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (prediction_id),
  KEY idx_pred_user_date (user_id, created_at),
  KEY idx_pred_disease_date (disease, created_at),
  KEY idx_pred_patient (patient_id),
  CONSTRAINT fk_pred_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_pred_patient FOREIGN KEY (patient_id) REFERENCES patients (patient_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- datasets: dataset information for the admin and About pages
-- ---------------------------------------------------------------------
CREATE TABLE datasets (
  dataset_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name                VARCHAR(120) NOT NULL,
  disease_category    ENUM('diabetes','heart','parkinson') NOT NULL,
  source_name         VARCHAR(120) NOT NULL,
  source_url          VARCHAR(255) NOT NULL,
  version_note        VARCHAR(255) NULL,
  row_count           INT UNSIGNED NULL,
  feature_count       INT UNSIGNED NULL,
  target_description  VARCHAR(255) NULL,
  description         TEXT NULL,
  class_distribution  JSON NULL,
  file_path           VARCHAR(255) NULL,
  downloaded_on       DATE NULL,
  updated_at          DATETIME NULL,
  PRIMARY KEY (dataset_id),
  UNIQUE KEY uq_datasets_category (disease_category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- model_metrics: evaluation results of all 12 models (+ baselines)
-- ---------------------------------------------------------------------
CREATE TABLE model_metrics (
  metric_id        INT UNSIGNED NOT NULL AUTO_INCREMENT,
  dataset_id       INT UNSIGNED NOT NULL,
  disease          ENUM('diabetes','heart','parkinson') NOT NULL,
  algorithm        VARCHAR(60) NOT NULL,
  accuracy         DECIMAL(6,4) NULL,
  precision_score  DECIMAL(6,4) NULL,
  recall_score     DECIMAL(6,4) NULL,
  f1_score         DECIMAL(6,4) NULL,
  roc_auc          DECIMAL(6,4) NULL,
  specificity      DECIMAL(6,4) NULL,
  tn               INT NULL,
  fp               INT NULL,
  fn               INT NULL,
  tp               INT NULL,
  cv_mean_f1       DECIMAL(6,4) NULL,
  cv_std_f1        DECIMAL(6,4) NULL,
  cv_mean_recall   DECIMAL(6,4) NULL,
  cv_mean_auc      DECIMAL(6,4) NULL,
  selection_score  DECIMAL(6,4) NULL,
  best_params      JSON NULL,
  roc_curve        JSON NULL,
  trained_at       DATETIME NULL,
  model_file       VARCHAR(255) NULL,
  is_active        TINYINT(1) NOT NULL DEFAULT 0,
  is_baseline      TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (metric_id),
  KEY idx_metrics_disease (disease),
  CONSTRAINT fk_metrics_dataset FOREIGN KEY (dataset_id) REFERENCES datasets (dataset_id)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- recommendations: pre-written health-awareness text (FR-REC, A-5)
-- ---------------------------------------------------------------------
CREATE TABLE recommendations (
  rec_id        INT UNSIGNED NOT NULL AUTO_INCREMENT,
  disease       ENUM('diabetes','heart','parkinson') NOT NULL,
  result_label  TINYINT(1) NOT NULL,
  title         VARCHAR(120) NOT NULL,
  text          TEXT NOT NULL,
  sort_order    INT NOT NULL DEFAULT 0,
  PRIMARY KEY (rec_id),
  KEY idx_rec_disease (disease, result_label)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- audit_log: logins and administrator actions
-- ---------------------------------------------------------------------
CREATE TABLE audit_log (
  log_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id     INT UNSIGNED NULL,
  action      VARCHAR(60) NOT NULL,
  details     VARCHAR(255) NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (log_id),
  KEY idx_audit_date (created_at),
  CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  Seed data
-- =====================================================================

-- First administrator (A-2). Username: admin   Password: Admin@12345
-- Change the password after the first login (Profile -> Change password),
-- or create your own admin with:  python scripts/create_admin.py
INSERT INTO users (full_name, username, email, password_hash, role, status, created_at)
VALUES ('System Administrator', 'admin', 'admin@smarthealthcare.local',
        '$2b$12$ZfCXdcSs.R0B3XfcpcXTyeIa7NZYTBa.hCf4nVKcdGwHVauFGs4Eq', 'admin', 'active', NOW());
INSERT INTO patients (user_id, created_at) VALUES (LAST_INSERT_ID(), NOW());

-- Dataset information (row counts are refreshed by ml/train_models.py)
INSERT INTO datasets (name, disease_category, source_name, source_url, version_note, row_count,
                      feature_count, target_description, description, file_path, downloaded_on) VALUES
('Pima Indians Diabetes Database', 'diabetes', 'Hugging Face (khoaguin/pima-indians-diabetes-database)',
 'https://huggingface.co/datasets/khoaguin/pima-indians-diabetes-database',
 'diabetes.csv - original 768-row version', 768, 8,
 'Outcome: 1 = diabetes, 0 = no diabetes',
 'Diagnostic measurements of female patients of Pima Indian heritage aged 21 or older (National Institute of Diabetes and Digestive and Kidney Diseases). Zero values in Glucose, BloodPressure, SkinThickness, Insulin and BMI are missing-value placeholders.',
 'data/raw/diabetes/diabetes.csv', '2026-11-10'),
('UCI Heart Disease (Cleveland, processed)', 'heart', 'UCI Machine Learning Repository (dataset 45)',
 'https://archive.ics.uci.edu/dataset/45/heart+disease',
 'processed.cleveland.data - 14-attribute version', 303, 13,
 'num > 0 = heart disease present (1), num = 0 = absent (0)',
 'Clinical and exercise-test attributes of patients from the Cleveland Clinic Foundation. The processed file uses the 14 attributes used in published experiments; 6 rows have missing ca or thal values.',
 'data/raw/heart_disease/processed.cleveland.data', '2026-11-10'),
('UCI Parkinsons (Oxford voice measurements)', 'parkinson', 'UCI Machine Learning Repository (dataset 174)',
 'https://archive.ics.uci.edu/dataset/174/parkinsons',
 'parkinsons.data - 195 recordings', 195, 22,
 'status: 1 = Parkinson''s disease, 0 = healthy',
 'Biomedical voice measurements (about six recordings per person). Created by Max Little, University of Oxford, with the National Centre for Voice and Speech, Denver. Multiple recordings per subject require a subject-wise split.',
 'data/raw/parkinsons/parkinsons.data', '2026-11-10');

-- Pre-written health-awareness information (no diagnosis, no drug names or doses,
-- no emergency instructions - FR-REC-02)
INSERT INTO recommendations (disease, result_label, title, text, sort_order) VALUES
('diabetes', 1, 'Talk to a healthcare professional', 'The model output suggests that some of the values you entered resemble records labelled as diabetes in the training data. Only a qualified healthcare professional can assess your health, usually with laboratory tests such as fasting glucose or HbA1c.', 1),
('diabetes', 1, 'General healthy habits', 'Health organisations generally encourage a balanced diet rich in vegetables, whole grains and fibre, limiting sugary drinks, staying physically active on most days of the week and maintaining a healthy body weight.', 2),
('diabetes', 1, 'Know the common signs', 'Commonly described signs of high blood sugar include frequent thirst, frequent urination, tiredness and blurred vision. Discuss any symptoms you notice with a professional.', 3),
('diabetes', 0, 'Keep up healthy routines', 'A lower model estimate does not rule out diabetes. Regular health check-ups, a balanced diet, physical activity and adequate sleep support long-term health.', 1),
('diabetes', 0, 'Regular screening', 'People with a family history of diabetes or other risk factors are often advised to have periodic screening. Ask a healthcare professional what is suitable for you.', 2),
('heart', 1, 'Talk to a healthcare professional', 'The model output suggests that some entered values resemble records labelled as heart disease in the Cleveland dataset. A qualified professional can review your heart health with appropriate examinations and tests.', 1),
('heart', 1, 'Heart-healthy lifestyle', 'General guidance from heart-health organisations includes not smoking, regular physical activity, a diet low in saturated fat and salt, limiting alcohol, and managing stress.', 2),
('heart', 1, 'Know your numbers', 'Blood pressure, cholesterol and blood sugar are commonly monitored indicators of cardiovascular health. Ask a professional how often they should be checked for you.', 3),
('heart', 0, 'Keep your heart healthy', 'A lower model estimate is not a guarantee of heart health. Regular activity, a balanced diet, not smoking and periodic check-ups remain important.', 1),
('heart', 0, 'Regular check-ups', 'Routine measurement of blood pressure and cholesterol helps track cardiovascular health over time.', 2),
('parkinson', 1, 'Talk to a healthcare professional', 'The model output suggests that the voice features entered resemble recordings labelled as Parkinson''s disease. Parkinson''s disease can only be assessed by a qualified specialist, usually a neurologist, through clinical examination.', 1),
('parkinson', 1, 'About voice features', 'Voice measurements such as jitter, shimmer and noise ratios can be affected by many factors including colds, fatigue and recording conditions. A single estimate from voice data alone is not conclusive.', 2),
('parkinson', 1, 'General wellbeing', 'Regular physical activity, social engagement and good sleep are widely recommended for overall brain and body health.', 3),
('parkinson', 0, 'General wellbeing', 'A lower model estimate does not rule out any condition. If you have concerns about movement, tremor or speech changes, discuss them with a healthcare professional.', 1),
('parkinson', 0, 'About this model', 'The model was trained on a small dataset of 195 recordings and only uses dataset-derived voice features. Its estimate should be read as an educational demonstration.', 2);

-- =====================================================================
--  Limited-privilege application account (NFR-SEC-04). The app never
--  connects as root. Change the password here AND in the .env file.
-- =====================================================================
CREATE USER IF NOT EXISTS 'healthcare_app'@'localhost' IDENTIFIED BY 'Health@App2026';
CREATE USER IF NOT EXISTS 'healthcare_app'@'127.0.0.1' IDENTIFIED BY 'Health@App2026';
GRANT SELECT, INSERT, UPDATE, DELETE ON smart_healthcare.* TO 'healthcare_app'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON smart_healthcare.* TO 'healthcare_app'@'127.0.0.1';
FLUSH PRIVILEGES;
