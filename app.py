import os
import random
from datetime import datetime
from io import BytesIO

import pandas as pd
from flask import Flask, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import (
    add_activity_log,
    create_user,
    get_activity_log,
    get_alert_transactions,
    get_dashboard_stats,
    get_recent_transactions,
    get_user_by_id,
    get_user_by_username,
    get_user_profile,
    has_users,
    init_db,
    save_transaction,
    update_user_password,
    update_user_profile,
)
from model import FraudDetector, UPI_TRANSACTION_TYPES


FRAUD_ANALYST_ROLE = "fraud_analyst"
ROLE_LABEL = "Fraud Analyst"


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")


@app.template_filter("format_int")
def format_int(value):
    if value is None:
        return "0"
    return f"{int(value):,}"


@app.template_filter("format_amount")
def format_amount(value):
    if value is None:
        return "0.00"
    return f"{float(value):,.2f}"


login_manager = LoginManager(app)
login_manager.login_view = "login"  # type: ignore[assignment]


class User(UserMixin):
    def __init__(self, user_id, username, password_hash, role=FRAUD_ANALYST_ROLE):
        self.id = str(user_id)
        self.username = username
        self.password_hash = password_hash
        self.role = role or FRAUD_ANALYST_ROLE

    @staticmethod
    def from_row(row):
        if row is None:
            return None
        role = row["role"] if "role" in row.keys() else FRAUD_ANALYST_ROLE
        return User(row["id"], row["username"], row["password"], role)


@login_manager.user_loader
def load_user(user_id: str):
    return User.from_row(get_user_by_id(int(user_id)))


with app.app_context():
    init_db()


fraud_detector = FraudDetector()


def compute_risk_and_decision(probability: float):
    risk_score = int(round(probability * 100))
    if risk_score > 70:
        risk_level = "HIGH"
        decision = "Block Transaction"
    elif risk_score >= 40:
        risk_level = "MEDIUM"
        decision = "Require OTP Verification"
    else:
        risk_level = "LOW"
        decision = "Allow Transaction"
    return risk_score, risk_level, decision


def build_fraud_chart_data(stats):
    total_transactions = stats["total_transactions"]
    fraud_transactions = stats["fraud_transactions"]
    safe_transactions = max(total_transactions - fraud_transactions, 0)

    if total_transactions == 0:
        return {"labels": ["No Data"], "values": [1]}

    return {
        "labels": ["Safe Transactions", "Fraudulent Transactions"],
        "values": [safe_transactions, fraud_transactions],
    }


def build_dashboard_snapshot(user_id: int):
    stats = get_dashboard_stats(user_id)
    stats_view = {
        **stats,
        "fraud_count": stats["fraud_transactions"],
        "fraud_rate": stats["fraud_percentage"],
    }
    return {
        "stats": stats_view,
        "fraud_chart_data": build_fraud_chart_data(stats),
        "alert_transactions": get_alert_transactions(user_id=user_id, limit=10),
        "recent_transactions": get_recent_transactions(user_id=user_id, limit=10),
    }


def generate_upi_transaction():
    transaction_type = random.choices(
        population=UPI_TRANSACTION_TYPES,
        weights=[0.30, 0.28, 0.16, 0.16, 0.10],
        k=1,
    )[0]

    amount_ranges = {
        "P2P_TRANSFER": (500, 45000),
        "MERCHANT_PAYMENT": (100, 18000),
        "BILL_PAYMENT": (300, 15000),
        "REQUEST_PAYMENT": (1000, 75000),
        "AUTOPAY": (250, 12000),
    }

    amount_min, amount_max = amount_ranges[transaction_type]
    amount = round(random.triangular(amount_min, amount_max, amount_min * 1.8), 2)

    if random.random() < 0.12:
        amount = round(min(amount * random.uniform(3.5, 9.0), 850000), 2)

    if random.random() < 0.2:
        oldbalance_org = round(amount * random.uniform(1.02, 1.28), 2)
    else:
        oldbalance_org = round(amount + random.uniform(4000, 180000), 2)

    newbalance_org = round(max(oldbalance_org - amount, 0), 2)

    recipient_balance_ranges = {
        "P2P_TRANSFER": (0, 25000),
        "MERCHANT_PAYMENT": (5000, 200000),
        "BILL_PAYMENT": (10000, 250000),
        "REQUEST_PAYMENT": (0, 18000),
        "AUTOPAY": (10000, 180000),
    }
    recipient_min, recipient_max = recipient_balance_ranges[transaction_type]
    oldbalance_dest = round(random.uniform(recipient_min, recipient_max), 2)

    if random.random() < 0.18:
        oldbalance_dest = round(random.uniform(0, 900), 2)

    newbalance_dest = round(oldbalance_dest + amount, 2)
    timestamp = datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    transaction_id = f"UPI-{datetime.utcnow():%Y%m%d%H%M%S}-{random.randint(100000, 999999)}"

    return {
        "transaction_id": transaction_id,
        "amount": amount,
        "transaction_type": transaction_type,
        "oldbalanceOrg": oldbalance_org,
        "newbalanceOrg": newbalance_org,
        "oldbalanceDest": oldbalance_dest,
        "newbalanceDest": newbalance_dest,
        "timestamp": timestamp,
    }


def calibrate_upi_probability(model_probability: float, transaction: dict):
    probability = model_probability
    amount = float(transaction["amount"])
    oldbalance_dest = float(transaction["oldbalanceDest"])
    transaction_ratio = amount / (float(transaction["oldbalanceOrg"]) + 1)

    if amount >= 200000:
        probability += 0.18
    elif amount >= 100000:
        probability += 0.10

    if oldbalance_dest <= 1500:
        probability += 0.12

    if transaction_ratio >= 0.9:
        probability += 0.18
    elif transaction_ratio >= 0.55:
        probability += 0.08

    type_adjustment = {
        "P2P_TRANSFER": 0.04,
        "MERCHANT_PAYMENT": -0.06,
        "BILL_PAYMENT": -0.08,
        "REQUEST_PAYMENT": 0.07,
        "AUTOPAY": -0.10,
    }
    probability += type_adjustment.get(transaction["transaction_type"], 0.0)
    return max(0.01, min(probability, 0.99))


def analyze_transaction(transaction: dict):
    model_input = pd.DataFrame(
        [
            {
                "amount": transaction["amount"],
                "transaction_type": transaction["transaction_type"],
                "oldbalanceOrg": transaction["oldbalanceOrg"],
                "newbalanceOrg": transaction["newbalanceOrg"],
                "oldbalanceDest": transaction["oldbalanceDest"],
                "newbalanceDest": transaction["newbalanceDest"],
            }
        ]
    )
    prediction_output = fraud_detector.predict(model_input)
    model_probability = float(prediction_output["probabilities"][0])
    probability = calibrate_upi_probability(model_probability, transaction)
    prediction = int(probability >= 0.5)
    risk_score, risk_level, decision = compute_risk_and_decision(probability)

    return {
        "probability": round(probability, 4),
        "prediction": prediction,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "decision": decision,
    }


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if not has_users():
        return redirect(url_for("register"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "GET" and not has_users():
        flash("Create the first fraud analyst account to access the dashboard.", "info")
        return redirect(url_for("register"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user_row = get_user_by_username(username)
        user = User.from_row(user_row)

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            add_activity_log(int(user.id), "Login", "Accessed Fraud Monitoring Dashboard")
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.", "danger")
            return redirect(url_for("register"))

        if get_user_by_username(username):
            flash("Username already exists. Please choose another.", "danger")
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)
        create_user(username, password_hash, FRAUD_ANALYST_ROLE)
        flash("Fraud analyst account created. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = int(current_user.id)
    profile_data = get_user_profile(user_id)
    display_name = (profile_data and profile_data.get("display_name")) or current_user.username
    email = (profile_data and profile_data.get("email")) or ""

    if request.method == "POST":
        action = request.form.get("action")
        if action == "edit_profile":
            display_name = request.form.get("display_name", "").strip() or current_user.username
            email = request.form.get("email", "").strip()
            update_user_profile(user_id, display_name, email)
            add_activity_log(user_id, "Edit Profile", "Updated fraud analyst profile details")
            flash("Profile updated successfully.", "success")
            return redirect(url_for("profile"))

        if action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")
            user_row = get_user_by_id(user_id)

            if not user_row or not check_password_hash(user_row["password"], current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("profile"))
            if not new_pw or len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
                return redirect(url_for("profile"))
            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("profile"))

            update_user_password(user_id, generate_password_hash(new_pw))
            add_activity_log(user_id, "Change Password", "Updated fraud analyst password")
            flash("Password changed successfully.", "success")
            return redirect(url_for("profile"))

    return render_template(
        "profile.html",
        username=current_user.username,
        role_label=ROLE_LABEL,
        role_class="analyst",
        display_name=display_name,
        email=email,
        activity_log=get_activity_log(user_id),
    )


@app.route("/settings")
@login_required
def settings():
    return render_template(
        "settings.html",
        username=current_user.username,
        role_label=ROLE_LABEL,
        role_class="analyst",
    )


@app.route("/dashboard")
@login_required
def dashboard():
    snapshot = build_dashboard_snapshot(int(current_user.id))
    model_info = fraud_detector.get_model_info()
    return render_template(
        "dashboard.html",
        username=current_user.username,
        role_label=ROLE_LABEL,
        role_class="analyst",
        dashboard_snapshot=snapshot,
        feature_importance=model_info.get("top_features", []),
        model_metrics=model_info.get("metrics", {}),
    )


@app.route("/export_report")
@login_required
def export_report():
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        flash("Report generation library is not available.", "danger")
        return redirect(url_for("dashboard"))

    stats = get_dashboard_stats(int(current_user.id))
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 50

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(50, y, "UPI FraudShield - Fraud Monitoring Report")
    y -= 30
    pdf.setFont("Helvetica", 11)
    pdf.drawString(50, y, f"Analyst: {current_user.username}")
    y -= 20
    pdf.drawString(50, y, f"Generated: {datetime.utcnow().replace(microsecond=0).isoformat()}Z")
    y -= 30
    pdf.drawString(50, y, f"Total Transactions: {stats['total_transactions']}")
    y -= 20
    pdf.drawString(50, y, f"Fraud Transactions: {stats['fraud_transactions']}")
    y -= 20
    pdf.drawString(50, y, f"Total Amount: Rs. {stats['total_amount']:.2f}")
    y -= 20
    pdf.drawString(50, y, f"Fraud Amount: Rs. {stats['fraud_amount']:.2f}")
    y -= 20
    pdf.drawString(50, y, f"Active Alerts: {stats['active_alerts']}")
    y -= 20
    pdf.drawString(50, y, f"Fraud Rate: {stats['fraud_percentage']:.2f}%")

    pdf.showPage()
    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="upi_fraudshield_report.pdf",
    )


@app.route("/api/dashboard_snapshot")
@login_required
def api_dashboard_snapshot():
    return jsonify(build_dashboard_snapshot(int(current_user.id)))


@app.route("/simulate_transaction", methods=["GET"])
@login_required
def simulate_transaction():
    transaction = generate_upi_transaction()
    analysis = analyze_transaction(transaction)
    stored_transaction = {
        "user_id": int(current_user.id),
        **transaction,
        **analysis,
    }
    save_transaction(stored_transaction)
    latest = get_recent_transactions(user_id=int(current_user.id), limit=1)
    return jsonify(
        {
            "transaction": latest[0] if latest else stored_transaction,
            **analysis,
        }
    )


if __name__ == "__main__":
    app.run(debug=True)
