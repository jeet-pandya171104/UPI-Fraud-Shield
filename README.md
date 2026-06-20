# UPI FraudShield

UPI FraudShield is a Flask-based fraud monitoring dashboard that simulates UPI transactions, scores them with a machine learning model, stores the results in SQLite, and presents the output in a live analyst dashboard.

The project is designed as a demonstration of how a fraud detection workflow can be built end to end:

- user authentication for a fraud analyst
- synthetic UPI transaction generation
- machine learning based fraud scoring
- business-rule based risk calibration
- real-time dashboard monitoring
- alert tracking
- PDF report export
- profile and settings pages

Even if someone only reads this README, they should be able to understand what the project does, why it exists, how it works, and how to run it.

## Project Purpose

Digital payments are fast and convenient, but they are also vulnerable to fraud. This project demonstrates a practical fraud monitoring pipeline for UPI-style transactions.

Instead of connecting to a real payment gateway or bank system, the application simulates transaction traffic and then:

1. evaluates each transaction using a trained Random Forest model
2. adjusts the model score using fraud-focused business rules
3. converts the final score into a risk level and action
4. stores the result in a database
5. displays live fraud alerts and transaction summaries in a dashboard

The goal is to show how machine learning and application logic can work together in a usable fraud analytics product.

## What The Project Does

After logging in as a fraud analyst, the user can:

- open a monitoring dashboard
- simulate UPI transactions one by one or automatically
- see fraud alerts and recent transactions update live
- view total transactions, fraud count, fraud amount, fraud rate, and active alerts
- inspect the model's top feature importance values
- download a PDF report summarizing current fraud statistics
- manage profile information and password
- use theme and UI preference controls

## Main Features

- Fraud analyst login and registration flow
- Password hashing using Werkzeug
- Session management using Flask-Login
- SQLite database for persistent storage
- Synthetic UPI transaction generator
- Machine learning fraud detection using Random Forest
- Class imbalance handling using SMOTE
- Feature engineering for fraud scoring
- Risk score, risk level, and recommended action generation
- Fraud alert panel and live transaction feed
- Auto-refresh dashboard snapshot API
- PDF report export using ReportLab
- Lightweight i18n structure with English translations
- Theme persistence using browser localStorage

## Tools And Technologies Used

### Backend

- Python
- Flask
- Flask-Login
- SQLite
- pandas
- NumPy
- scikit-learn
- imbalanced-learn
- joblib
- ReportLab
- Werkzeug

### Frontend

- HTML
- CSS
- JavaScript
- Bootstrap 5
- Chart.js
- Font Awesome
- Google Fonts (Orbitron)

### Deployment / Packaging Related

- gunicorn is listed in `requirements.txt` for production-style deployment on Linux-based servers

### Notes About Dependencies

- The current dashboard charts are rendered with Chart.js in the browser.
- `plotly` and `dash` are present in `requirements.txt`, but they are not actively used by the current codebase.

## Project Structure

The source code lives in the inner `upi_fraudshield/` folder.

```text
upi_fraudshield/
|-- README.md
|-- upi_fraudshield/
|   |-- app.py
|   |-- db.py
|   |-- model.py
|   |-- requirements.txt
|   |-- upi_fraud_detection_model.pkl
|   |-- upi_fraud_dataset.csv
|   |-- instance/
|   |   `-- fraudshield.db
|   |-- templates/
|   |   |-- login.html
|   |   |-- register.html
|   |   |-- dashboard.html
|   |   |-- profile.html
|   |   `-- settings.html
|   `-- static/
|       |-- css/
|       |-- js/
|       `-- translations/
```

## How The Application Works

### 1. Application startup

When the app starts:

- Flask initializes the web server
- SQLite tables are created if they do not already exist
- the fraud detection model is loaded from disk
- if no saved model exists, a new model is trained automatically

### 2. User access flow

- if no user exists, the app redirects the first visitor to registration
- once a fraud analyst account is created, users can log in
- authenticated users are redirected to the dashboard

### 3. Transaction simulation flow

When the user clicks `Simulate` or enables auto mode:

- a synthetic UPI transaction is generated
- the transaction is converted into model input features
- the ML model predicts fraud probability
- rule-based calibration adjusts the probability
- the final result becomes:
  - `prediction`
  - `risk_score`
  - `risk_level`
  - `decision`
- the transaction is saved in SQLite
- the dashboard refreshes with updated stats and tables

## Fraud Detection Logic

This is the most important part of the project.

### A. Transaction generation

The app generates synthetic UPI transactions across five transaction types:

- `P2P_TRANSFER`
- `MERCHANT_PAYMENT`
- `BILL_PAYMENT`
- `REQUEST_PAYMENT`
- `AUTOPAY`

For each generated transaction, the system creates values such as:

- transaction amount
- sender old balance
- sender new balance
- receiver old balance
- receiver new balance
- timestamp
- transaction id

The generator intentionally creates both normal and suspicious-looking balance and amount patterns.

### B. Model training

The model is implemented in `model.py`.

Training process:

1. generate a synthetic fraud dataset with about 6000 records
2. preprocess the data
3. encode transaction type into numeric form
4. create engineered features
5. split data into training and test sets
6. balance the training data with SMOTE
7. train a Random Forest classifier
8. evaluate the model with accuracy, precision, recall, F1, AUC, and confusion matrix
9. save the trained model with joblib
10. save the generated dataset as CSV

### C. Engineered features

The model does not rely only on raw transaction values. It also builds derived fraud indicators:

- `type_encoded`
- `balance_change_Org`
- `balance_change_Dest`
- `transaction_ratio`

These help the classifier detect patterns such as:

- unusually large debits
- near-total balance depletion
- low receiver balance before credit
- suspicious relationships between balance and transaction amount

### D. Probability calibration

After the model returns a fraud probability, the application applies extra fraud-oriented logic in `app.py`.

The probability is increased when:

- the amount is very high
- the destination account balance is very low
- the transaction consumes most of the sender balance
- the transaction type is typically riskier

This makes the demo more realistic because fraud systems often combine:

- statistical model output
- domain rules
- business policy thresholds

### E. Final decision logic

The calibrated probability is converted into a risk score from `0` to `100`.

Decision rules:

- above `70`: `HIGH` risk, `Block Transaction`
- `40` to `70`: `MEDIUM` risk, `Require OTP Verification`
- below `40`: `LOW` risk, `Allow Transaction`

Fraud classification rule:

- if final probability is `>= 0.5`, the transaction is marked as fraud

## Dashboard Logic

The dashboard is not static. It behaves like a small monitoring console.

### What appears on the dashboard

- total transactions
- fraud detected count
- total transaction amount
- fraud amount
- fraud rate
- active alerts
- fraud alerts panel
- recent transaction feed
- fraud vs safe pie chart
- feature importance chart

### Real-time behavior

- clicking `Simulate` generates one transaction
- clicking `Auto` starts automatic simulation every 8 seconds
- the dashboard snapshot refreshes every 15 seconds

### Alert logic

A transaction is considered an active alert when:

- `risk_score >= 40`

That means both medium-risk and high-risk transactions appear as alerts.

## Database Design

The app uses SQLite and stores data in:

- `instance/fraudshield.db`

### Main tables

#### `users`

Stores:

- username
- hashed password
- role
- created timestamp

#### `transactions`

Stores:

- user id
- transaction id
- amount
- transaction type
- sender balances
- receiver balances
- fraud probability
- risk score
- risk level
- decision
- fraud prediction
- timestamp

#### `user_profile`

Stores:

- display name
- email

#### `activity_log`

Stores:

- user actions
- action details
- timestamps

The database initialization logic also performs lightweight schema migration by adding missing columns when needed.

## Authentication And Security

- User passwords are hashed using Werkzeug utilities.
- Session management is handled with Flask-Login.
- Most application pages require authentication.
- The Flask `SECRET_KEY` can be configured through an environment variable.

Current default:

- if `SECRET_KEY` is not set, the app uses `dev-secret-change-me`

For real deployment, this should be replaced with a strong secret.

## Report Export

The application can generate a PDF report from the dashboard using ReportLab.

The report includes:

- analyst username
- generation timestamp
- total transactions
- fraud transactions
- total amount
- fraud amount
- active alerts
- fraud rate

## Profile, Settings, And UI Behavior

### Profile page

The profile page supports:

- view profile information
- edit display name and email
- change password
- review recent activity log

### Settings page

The settings page demonstrates:

- notification toggles
- two-factor authentication mock toggle
- theme switching
- privacy preferences

Some settings are UI-level demo settings and use browser localStorage rather than backend persistence.

### Internationalization

The project includes a lightweight translation loader and currently supports English labels through:

- `static/translations/en.json`

## Routes And Endpoints

### Page routes

| Route | Purpose |
|---|---|
| `/` | Entry route, redirects to register/login/dashboard |
| `/login` | Fraud analyst login |
| `/register` | Create the first analyst account |
| `/logout` | Logout and clear session |
| `/dashboard` | Main fraud monitoring dashboard |
| `/profile` | Profile management page |
| `/settings` | Settings page |
| `/export_report` | Download PDF report |

### API-style routes

| Route | Purpose |
|---|---|
| `/api/dashboard_snapshot` | Returns JSON snapshot for live dashboard updates |
| `/simulate_transaction` | Generates, scores, stores, and returns a simulated transaction |

## How To Run The Project

These instructions assume you are starting from the folder that contains this README.

### 1. Open the source folder

```powershell
cd .\upi_fraudshield\
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\activate
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Run the Flask app

```powershell
python app.py
```

### 5. Open in browser

Visit:

```text
http://127.0.0.1:5000
```

### First-time usage

- if no user exists, you will be redirected to registration
- create a fraud analyst account
- log in
- open the dashboard
- simulate transactions and observe alerts

## Alternative Run Command For This Workspace

In this current workspace, the app successfully starts when launched with the bundled virtual environment from the parent folder.

From the workspace root:

```powershell
.\venv\Scripts\python.exe .\upi_fraudshield\upi_fraudshield\app.py
```

This is useful if the active system Python does not have the required packages installed.

## Requirements

Python packages listed in the project:

- Flask
- Werkzeug
- scikit-learn
- pandas
- numpy
- plotly
- dash
- reportlab
- imbalanced-learn
- joblib
- Flask-Login
- gunicorn

Recommended Python version:

- Python 3.10 or newer

## Files That Matter Most

If someone wants to understand the project quickly, these are the most important files:

- `upi_fraudshield/app.py` - Flask routes, dashboard logic, transaction simulation, risk decisions
- `upi_fraudshield/model.py` - data generation, preprocessing, training, prediction, metrics
- `upi_fraudshield/db.py` - SQLite schema and data access functions
- `upi_fraudshield/templates/dashboard.html` - main monitoring UI and live update logic
- `upi_fraudshield/templates/profile.html` - profile and activity page
- `upi_fraudshield/templates/settings.html` - settings UI and theme-related controls
- `upi_fraudshield/static/js/i18n.js` - lightweight translation loader
- `upi_fraudshield/static/js/theme.js` - dark/light theme persistence

## Why This Project Is Useful

This project is useful as:

- a college major project
- a machine learning plus web development portfolio project
- a fraud detection system prototype
- a demo of analyst-facing dashboard design
- a practical example of combining ML with business rules

It shows more than just a model. It shows a full workflow:

- data generation
- model training
- inference
- persistence
- visualization
- reporting
- user management

## Current Limitations

- Transactions are simulated, not collected from a real UPI provider.
- The dataset is synthetic, not real banking data.
- The settings page is partly demonstrational and not fully persisted to the backend.
- There is only one functional role in the system: fraud analyst.
- The project uses SQLite, which is great for demos and local projects but not ideal for high-scale production workloads.
- The current model is trained locally and does not support scheduled retraining.
- The dashboard uses polling rather than WebSockets for live updates.

## Possible Future Improvements

- integrate real transaction streams or CSV import
- add admin and multi-role support
- support email or SMS notifications
- add transaction history filtering and search
- add model retraining from uploaded datasets
- add REST API authentication tokens
- use PostgreSQL or MySQL for production
- replace polling with WebSocket-based real-time updates
- containerize with Docker
- deploy to a cloud platform

## Troubleshooting

### `ModuleNotFoundError` when running `python app.py`

This usually means the wrong Python interpreter is being used.

Fix:

- activate the correct virtual environment
- install dependencies from `requirements.txt`
- then run `python app.py` again

### VS Code shows import errors but terminal run works

The repository already includes an `ide_setup.md` file explaining how to point VS Code to the correct interpreter.

## Summary

UPI FraudShield is a complete demo application for simulated UPI fraud monitoring. It combines Flask, SQLite, and machine learning into a single system that can generate transactions, score fraud risk, surface alerts, and export reports through a clean dashboard workflow.

If you upload this project, this README should give reviewers a clear understanding of:

- what the project does
- why it exists
- how the fraud logic works
- which tools and technologies were used
- how to run it locally
