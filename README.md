# 📡 ChurnTelSynth AI – Synthetic Telecom Usage & Churn Generator

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-Frontend-646CFF?style=for-the-badge&logo=vite)
![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-ML-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)

## 📌 Project Overview

**ChurnTelSynth AI** is a full-stack AI-powered synthetic data generation and machine learning benchmarking platform designed for the telecommunications industry.

The platform generates realistic telecom customer datasets using a calibrated causal modeling engine, allowing users to simulate different customer behaviors, subscription patterns, billing conditions, and churn scenarios.

It also provides an integrated machine learning laboratory to train, evaluate, and compare classification models, including Random Forest, Logistic Regression, and Gradient Boosting.

With secure user authentication, isolated user-specific datasets, interactive analytics dashboards, and CSV/Excel exports, ChurnTelSynth AI provides an end-to-end environment for synthetic telecom data generation and churn analysis.

---

## 🌟 Key Features & Capabilities

### 1. 17 Telecom Customer Attributes

Generates realistic synthetic customer records containing 17 mandatory attributes:

- **Customer Demographics:** Customer_ID, Age, Gender, Location.
- **Plan & Contract:** Subscription_Plan, Contract_Type, Tenure.
- **Billing & Friction:** Monthly_Charges, Total_Charges, Payment_Method, Payment_Delays.
- **Service & Usage:** Data_Usage_GB, Call_Minutes, SMS_Count, Internet_Service_Type, Support_Calls.
- **Target Variable:** Churn (Yes/No).

### 2. Calibrated Causal Data Generation Engine

Unlike simple random data generation, the platform incorporates behavioral relationships that influence customer churn probability.

Key behavioral factors include:

- **Contract Friction:** Month-to-month contracts have higher baseline churn risk than long-term contracts.
- **Support Complaints:** Customer dissatisfaction increases non-linearly with repeated support calls.
- **Tenure Loyalty:** Churn probability decreases with increasing customer tenure.
- **Billing Stress:** Payment delays increase cancellation likelihood.
- **Value Disparity:** Higher charges without corresponding service value increase churn risk.

**Brent's Root-Finding Calibration:** Dynamically calibrates population-level logit intercepts to match target churn percentages.

### 3. Five Realistic Scenario Presets

Users can generate datasets under different telecom business conditions.

| Scenario | Target Churn Rate | Description |
|---|---:|---|
| High Churn | ~52% | Elevated prices, frequent complaints and payment delays |
| Low Churn | ~11% | High satisfaction, autopay loyalty and long-term contracts |
| Premium Plan | ~22% | Premium-tier customers with higher data consumption |
| New Plan Launch | ~32% | Short-tenure customers and promotional pricing |
| Mixed Usage | ~26% | Heterogeneous customer demographics and usage patterns |

### 4. Machine Learning Benchmarking Lab

Train and compare three classification algorithms using generated datasets:

- Random Forest
- Logistic Regression
- Gradient Boosting (GBM)

The evaluation module provides:

- Accuracy
- Precision
- Recall
- F1-Score
- ROC-AUC
- Confusion Matrix
- Feature Importance
- Interactive ROC Curve

The ML pipeline uses stratified train-test splitting and preprocessing for categorical and numerical features.

### 5. Secure Authentication & Multi-User Architecture

The platform incorporates a modular authentication system to support multiple users securely.

Security features include:

- User registration and login.
- Password hashing using **Argon2id**.
- **JWT-based authentication**.
- HttpOnly cookie-based token storage.
- Protected backend API endpoints.
- User-specific dataset ownership.
- Multi-user data isolation.
- Secure logout and session handling.

Each authenticated user accesses their own datasets, preventing unauthorized access to another user's stored data.

### 6. Interactive Analytics Dashboard

Provides visual insights into generated telecom datasets through:

- Customer distribution analysis.
- Churn distribution.
- Subscription plan analysis.
- Usage and billing statistics.
- Customer behavior indicators.
- Interactive charts and KPIs.

### 7. Dual Export Formats

Users can download generated datasets in:

- CSV
- Microsoft Excel (.xlsx)

---

## 🏗️ System Architecture

The project follows a modular full-stack architecture.

```text
ChurnTelSynth_AI/
│
├── backend/
│   │
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   │
│   │   ├── api/
│   │   │   └── routes.py
│   │   │
│   │   ├── auth/
│   │   │   ├── __init__.py
│   │   │   ├── models.py
│   │   │   ├── routes.py
│   │   │   ├── schemas.py
│   │   │   └── security.py
│   │   │
│   │   ├── generator/
│   │   │   ├── gemini_shaper.py
│   │   │   ├── scenarios.py
│   │   │   └── telecom_synth.py
│   │   │
│   │   ├── ml/
│   │   │   └── model_trainer.py
│   │   │
│   │   └── storage/
│   │       └── dataset_manager.py
│   │
│   ├── tests/
│   │   ├── test_api_endpoints.py
│   │   ├── test_auth.py
│   │   ├── test_multi_user_isolation.py
│   │   └── test_synth_engine.py
│   │
│   ├── requirements.txt
│   ├── run.py
│   └── list_gemini_models.py
│
├── frontend/
│   │
│   ├── src/
│   │   ├── components/
│   │   │   ├── AuthBrandPanel.jsx
│   │   │   ├── Navbar.jsx
│   │   │   └── Sidebar.jsx
│   │   │
│   │   ├── context/
│   │   │   └── AuthContext.jsx
│   │   │
│   │   ├── pages/
│   │   │   ├── HomePage.jsx
│   │   │   ├── GeneratorPage.jsx
│   │   │   ├── AnalyticsPage.jsx
│   │   │   ├── PreviewPage.jsx
│   │   │   ├── ModelEvaluationPage.jsx
│   │   │   ├── LoginPage.jsx
│   │   │   └── RegisterPage.jsx
│   │   │
│   │   ├── services/
│   │   │   └── api.js
│   │   │
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   │
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
│
└── README.md
```

### Backend Architecture

| Module | Responsibility |
|---|---|
| API | Dataset generation, preview, analytics and export endpoints |
| Auth | User registration, login, authentication and authorization |
| Generator | Synthetic telecom data generation and scenario configuration |
| ML | Model training, preprocessing and evaluation |
| Storage | Dataset persistence, retrieval and export management |

### Frontend Architecture

The React application provides separate interfaces for authentication, dataset generation, data exploration, analytics and model evaluation.

Authentication state is managed through React Context, while API communication is centralized through a unified API service.

---

## 🔐 Authentication & Security

The application implements a modular authentication architecture.

### Authentication Workflow

1. A new user registers using the registration interface.
2. Passwords are securely hashed using Argon2id.
3. During login, credentials are verified against the stored password hash.
4. A JWT is issued after successful authentication.
5. The token is stored in an HttpOnly cookie.
6. Protected API endpoints validate authentication before processing requests.
7. Dataset access is restricted according to user ownership.

### Security Technologies

| Technology | Purpose |
|---|---|
| Argon2id | Secure password hashing |
| JWT | Authentication token |
| HttpOnly Cookies | Protect token access from client-side JavaScript |
| FastAPI | Backend authentication and API protection |
| User Isolation | Restrict dataset access between users |

---

## 🛠️ Technology Stack

### Frontend
- React.js
- JavaScript
- Vite
- Chart.js
- Lucide React
- CSS

### Backend
- Python
- FastAPI
- Uvicorn
- Pydantic

### Machine Learning & Data Processing
- Scikit-learn
- NumPy
- Pandas

### Database & Storage
- SQLite

### Authentication & Security
- Argon2id
- JWT
- HttpOnly Cookies

### AI Integration
- Google Gemini API

### Development Tools
- Git
- GitHub
- VS Code

---

## 🚀 Getting Started

Follow these instructions to run the project locally.

### Prerequisites

Install the following:

- Python 3.10+ (tested with Python 3.11)
- Node.js 18+
- npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/sahithipolaki-1105/ChurnTelSynth-AI.git

cd ChurnTelSynth-AI
```

### 2. Set Up the Backend

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate the environment.

**Windows:**

```powershell
.\venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Set Up the Frontend

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Build the frontend:

```bash
npm run build
```

### 4. Run the Application

From the backend directory, with the virtual environment activated:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open your browser:

```text
http://127.0.0.1:8000
```

### Optional: Frontend Development Mode

For frontend development with Vite hot reload, use two terminals.

**Terminal 1 – Backend:**

```bash
cd backend

python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 – Frontend:**

```bash
cd frontend

npm run dev
```

Open the Vite development URL displayed in your terminal.

---

## 🧪 Automated Testing

The project includes automated tests covering authentication, API functionality, synthetic data generation and multi-user data isolation.

Run the complete backend test suite from the backend directory:

```bash
pytest tests -v
```

### Test Modules

| Test File | Testing Focus |
|---|---|
| test_auth.py | Registration, login and authentication |
| test_multi_user_isolation.py | User-specific dataset access and isolation |
| test_api_endpoints.py | API functionality and endpoint integration |
| test_synth_engine.py | Synthetic generation logic and data validation |

---

## 📊 Synthetic Dataset Schema

The generated dataset contains the following 17 attributes:

| # | Attribute | Type | Description |
|---|---|---|---|
| 1 | Customer_ID | String | Unique synthetic customer identifier |
| 2 | Age | Integer | Customer age (18–85) |
| 3 | Gender | Categorical | Male, Female, Non-Binary |
| 4 | Location | Categorical | Customer geographical location |
| 5 | Subscription_Plan | Categorical | Basic, Standard, Premium |
| 6 | Tenure | Integer | Customer tenure (1–72 months) |
| 7 | Monthly_Charges | Float | Monthly subscription charges |
| 8 | Total_Charges | Float | Total lifetime billing |
| 9 | Data_Usage_GB | Float | Monthly internet consumption |
| 10 | Call_Minutes | Integer | Monthly voice usage |
| 11 | SMS_Count | Integer | Monthly messaging volume |
| 12 | Support_Calls | Integer | Number of customer support calls |
| 13 | Payment_Method | Categorical | Customer payment method |
| 14 | Payment_Delays | Integer | Number of overdue billing cycles |
| 15 | Contract_Type | Categorical | Month-to-month, One year, Two year |
| 16 | Internet_Service_Type | Categorical | DSL, Fiber optic, 5G Wireless, None |
| 17 | Churn | Binary | Yes (Cancelled) / No (Retained) |

---

## 📈 Machine Learning Models

The integrated ML module supports three classification algorithms.

### 1. Random Forest
An ensemble learning algorithm that combines multiple decision trees to capture non-linear relationships and feature interactions.

### 2. Logistic Regression
A linear classification algorithm that estimates the probability of customer churn using a logistic function.

### 3. Gradient Boosting
An ensemble algorithm that builds sequential decision trees to improve prediction performance by minimizing residual errors.

### Evaluation Metrics

The platform reports:

- Accuracy
- Precision
- Recall
- F1-Score
- ROC-AUC
- Confusion Matrix
- Feature Importance
- ROC Curve

These metrics help evaluate and compare the predictive performance of different models.

---

## 🔮 Future Enhancements

Potential future improvements include:

- Advanced customer segmentation.
- Additional synthetic data generation scenarios.
- Expanded ML model benchmarking.
- Enhanced visualization and reporting.
- Production deployment and scalability improvements.

---

## 👩‍💻 Author

**Sahithi Polaki**

Computer Science Engineering Student

GitHub: [@sahithipolaki-1105](https://github.com/sahithipolaki-1105)

LinkedIn: [Sahithi Polaki](https://linkedin.com/in/sahithi1105/)

---

## 📜 License

This project is developed as an open-source synthetic AI intelligence platform for telecommunications customer lifecycle analysis and churn prediction.
