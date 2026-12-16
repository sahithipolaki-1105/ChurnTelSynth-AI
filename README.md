# 📡 ChurnTelSynth AI – Synthetic Telecom Usage & Churn Generator

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3+-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-5.2+-646CFF?style=for-the-badge&logo=vite&logoColor=white)](https://vitejs.dev)
[![Scikit-Learn](https://img.shields.io/badge/scikit--learn-1.4+-F7931E?style=for-the-badge&logo=scikit-learn&logoColor=white)](https://scikit-learn.org)

**ChurnTelSynth AI** is an AI-powered enterprise synthetic data generator and machine learning benchmarking platform tailored for the telecommunications sector. It generates realistic customer records, behavioral usage telemetry, subscription tiering, and causal customer churn outcomes across realistic lifecycle stages.

---

## 🌟 Key Capabilities & Highlights

1. **17 Mandatory Telecom Attributes:**
   - **Customer Demographics:** `Customer_ID`, `Age`, `Gender`, `Location`.
   - **Plan & Contract:** `Subscription_Plan` (Basic, Standard, Premium), `Contract_Type` (Month-to-month, One year, Two year), `Tenure` (1–72 Months).
   - **Billing & Friction:** `Monthly_Charges`, `Total_Charges`, `Payment_Method`, `Payment_Delays`.
   - **Service & Usage Telemetry:** `Data_Usage_GB`, `Call_Minutes`, `SMS_Count`, `Internet_Service_Type` (DSL, Fiber optic, 5G Wireless, None), `Support_Calls`.
   - **Target Ground Truth:** `Churn` (`Yes` / `No`).

2. **Calibrated Causal Engine (Not Detached Random Numbers):**
   - Incorporates realistic behavioral physics via calibrated logistic sigmoid logit modeling:
     - **Contract Friction:** Month-to-month contracts exhibit significantly higher baseline churn risk than 1-year and 2-year commitments.
     - **Support Complaints:** Non-linear exponential dissatisfaction curves when support tickets exceed 2 calls.
     - **Tenure Loyalty:** Diminishing churn probability over prolonged customer tenure.
     - **Billing Stress:** Delays in payment schedules multiply cancellation likelihood.
     - **Value Disparity:** Higher charges without commensurate broadband speeds (e.g. expensive DSL) accelerate churn.
   - **Brent's Root-Finding Calibration:** Dynamically calibrates population-level logit intercepts to strictly match target scenario churn percentages (e.g., 11%, 26%, 52%).

3. **5 Realistic Scenario Presets:**
   - 🔴 **High Churn Scenario (~52%):** Elevated prices, frequent complaints, payment delays, month-to-month dominance.
   - 🟢 **Low Churn Scenario (~11%):** High satisfaction, autopay loyalty, multi-year contracts, low support tickets.
   - 🟣 **Premium Plan Scenario (~22%):** 70% Premium tier accounts with heavy data consumption; churn sensitive to support resolution.
   - 🔵 **New Plan Launch Scenario (~32%):** Short tenure (1–12 mos), promotional tariff rates, high onboarding exploration.
   - ⚪ **Mixed Usage Scenario (~26%):** Industry-standard heterogeneous benchmark across all customer demographics.

4. **Machine Learning Benchmarking Lab:**
   - Train and compare **Random Forest**, **Logistic Regression**, and **Gradient Boosting (GBM)** models directly on generated synthetic datasets.
   - Stratified train-test splits (leakage-free preprocessor isolating categorical and numerical scales).
   - Real-time reporting of **Accuracy**, **Precision**, **Recall**, **F1-Score**, **Confusion Matrix**, **ROC-AUC**, and **Feature Importance Drivers**.

5. **Dual Export Formats:**
   - One-click downloads in standards-compliant **CSV** and Microsoft **Excel (.xlsx)**.

---

## 🏗️ System Architecture

```
ChurnTelSynth_AI/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI entrypoint, static frontend mount & CORS
│   │   ├── api/
│   │   │   └── routes.py              # Generation, telemetry summary, preview, export, ML endpoints
│   │   ├── generator/
│   │   │   ├── scenarios.py           # Scenario presets & calibration parameters
│   │   │   └── telecom_synth.py       # Causal synthetic engine & summary aggregators
│   │   ├── ml/
│   │   │   └── model_trainer.py       # Leak-free ML pipelines (RF, LR, GBM) & metric extractors
│   │   └── storage/
│   │       └── dataset_manager.py     # SQLite persistence, memory caching & XLSX/CSV exporters
│   ├── tests/
│   │   ├── test_synth_engine.py       # Causal rules, uniqueness & distribution tests
│   │   └── test_api_endpoints.py      # End-to-end API integration tests
│   ├── requirements.txt               # Backend Python dependencies
│   └── run.py                         # Standalone runner script
├── frontend/
│   ├── src/
│   │   ├── components/                # Sidebar, Navbar, Badges
│   │   ├── pages/
│   │   │   ├── HomePage.jsx           # Guide, schema overview, workflow
│   │   │   ├── GeneratorPage.jsx      # Scenario configuration & generation triggers
│   │   │   ├── PreviewPage.jsx        # Data table with pagination, search, sorting
│   │   │   ├── AnalyticsPage.jsx      # Chart.js dashboards & telemetry KPIs
│   │   │   └── ModelEvaluationPage.jsx# ML model training, Confusion Matrix & ROC curves
│   │   ├── services/
│   │   │   └── api.js                 # Unified API client
│   │   ├── App.jsx                    # Root view orchestrator
│   │   ├── main.jsx                   # React DOM root
│   │   └── index.css                  # Modern dark/slate design system
│   ├── package.json
│   └── vite.config.js
└── README.md
```

---

## 🚀 Quick Start Guide

### Prerequisites
- **Python 3.10+** (Tested on Python 3.11)
- **Node.js 18+** & **npm**

### 1. Setup Backend Environment

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
.\venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install Python requirements
pip install -r requirements.txt
```

### 2. Setup Frontend

```bash
# Navigate to frontend directory
cd ../frontend

# Install npm packages
npm install

# Build static production bundle
npm run build
```

### 3. Run the Application

You can run the application in **Production Mode** (single command serves both UI and API):

```bash
# From the backend directory with venv activated:
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open your browser at: **`http://127.0.0.1:8000`**

#### Optional: Frontend Development Mode with Hot Reload
If modifying frontend UI components with Vite hot reload:
```bash
# Terminal 1: Backend
cd backend && .\venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# Terminal 2: Frontend
cd frontend && npm run dev
```
Open your browser at: **`http://localhost:3000`** (requests automatically proxied to port 8000).

---

## 🧪 Running Automated Tests

Run the comprehensive unit, causal validation, and API integration test suites:

```bash
# Test synthetic generation engine and causal physics:
.\backend\venv\Scripts\python backend/tests/test_synth_engine.py

# Test API endpoints, exports, and ML training pipelines:
.\backend\venv\Scripts\python backend/tests/test_api_endpoints.py
```

---

## 📊 Synthetic Data Schema Details

| # | Attribute | Type | Description & Semantic Churn Impact |
|---|---|---|---|
| 1 | `Customer_ID` | String | Unique synthetic identifier (e.g., `SYN-TEL-10492`). |
| 2 | `Age` | Integer | 18–85; modulates data consumption and price sensitivity. |
| 3 | `Gender` | Categorical | `Male`, `Female`, `Non-Binary`. |
| 4 | `Location` | Categorical | Major telecom market states (California, Texas, New York, etc.). |
| 5 | `Subscription_Plan` | Categorical | `Basic`, `Standard`, `Premium`. Drives bandwidth allowances and pricing. |
| 6 | `Tenure` | Integer | 1–72 Months. Older accounts exhibit lower churn rates. |
| 7 | `Monthly_Charges` | Float | Base plan rate + add-ons ($25.00 – $145.00+). |
| 8 | `Total_Charges` | Float | Lifetime billing (Tenure × Monthly charges with noise). |
| 9 | `Data_Usage_GB` | Float | Monthly data volume (0.5 – 250+ GB). |
| 10 | `Call_Minutes` | Integer | Voice usage minutes (10 – 1,500 mins). |
| 11 | `SMS_Count` | Integer | Text messaging volume (0 – 500 texts). |
| 12 | `Support_Calls` | Integer | Support complaints (0–12). ≥3 calls exponentially spikes churn risk. |
| 13 | `Payment_Method` | Categorical | `Electronic Check`, `Mailed Check`, `Bank Transfer (automatic)`, `Credit Card (automatic)`. |
| 14 | `Payment_Delays` | Integer | Number of overdue billing cycles (0–5). |
| 15 | `Contract_Type` | Categorical | `Month-to-month`, `One year`, `Two year`. |
| 16 | `Internet_Service_Type`| Categorical | `DSL`, `Fiber optic`, `5G Wireless`, `None`. |
| 17 | `Churn` | Binary Target | `Yes` (Cancelled) or `No` (Retained). |

---

## 📈 Machine Learning Benchmarks

The built-in ML module trains and benchmarks three distinct classifier families:
- **Random Forest:** Handles non-linear thresholds and feature cross-interactions; automatically calculates feature importance scores.
- **Logistic Regression:** Regularized linear classification providing interpretable odds ratios and logit weights.
- **Gradient Boosting (GBM):** Sequential residual minimization yielding high precision on imbalanced churn cohorts.

Metrics reported:
- **Accuracy (%)**
- **Precision (%)**
- **Recall (%)**
- **F1-Score (%)**
- **ROC-AUC Score**
- **Full Confusion Matrix (TN, FP, FN, TP)**
- **Feature Importance Drivers Ranking**
- **Interactive Receiver Operating Characteristic (ROC) Curve**

---

## 📜 License
Developed as an open-source synthetic AI intelligence platform for telecommunications customer lifecycle optimization.
