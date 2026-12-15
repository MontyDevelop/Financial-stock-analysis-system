from datetime import datetime, timedelta
import os
import sqlite3

from flask import Flask, flash, redirect, render_template, request, session, url_for

from algorithms import (
    calculate_linear_regression,
    calculate_rsi,
    calculate_sma,
    merge_sort_stocks,
)
from data_parser import fetch_stock_data
from database import (
    create_price_alert,
    delete_price_alert,
    evaluate_user_alerts,
    get_db_connection,
    get_user_alerts,
    hash_password,
    init_db,
    verify_password,
)

app = Flask(__name__, template_folder="../templates")
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(24).hex())

init_db()


# ----- Login Security & 15-Minute Lockout Check -----
def verify_login_security(username_input, password_input):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT * FROM users WHERE username = ?",
            (username_input,),
        )
        user = cursor.fetchone()

        if user is None:
            return "INVALID_CREDENTIALS"

        if user["lockout_until"] is not None:
            current_time = datetime.now()
            lockout_until = datetime.fromisoformat(user["lockout_until"])

            if current_time < lockout_until:
                return "ACCOUNT_LOCKED_OUT"

            cursor.execute(
                "UPDATE users SET failed_attempts = 0, lockout_until = NULL WHERE user_id = ?",
                (user["user_id"],),
            )
            conn.commit()
            failed_attempts = 0
        else:
            failed_attempts = user["failed_attempts"]

        is_valid = verify_password(user["password_hash"], password_input)

        if is_valid:
            cursor.execute(
                "UPDATE users SET failed_attempts = 0 WHERE user_id = ?",
                (user["user_id"],),
            )
            conn.commit()
            return "LOGIN_SUCCESS"

        new_attempts = failed_attempts + 1

        if new_attempts >= 3:
            lockout_time = (datetime.now() + timedelta(minutes=15)).isoformat()
            cursor.execute(
                "UPDATE users SET failed_attempts = ?, lockout_until = ? WHERE user_id = ?",
                (new_attempts, lockout_time, user["user_id"]),
            )
            conn.commit()
            return "ACCOUNT_LOCKED_OUT"

        cursor.execute(
            "UPDATE users SET failed_attempts = ? WHERE user_id = ?",
            (new_attempts, user["user_id"]),
        )
        conn.commit()
        return "INVALID_CREDENTIALS"

    finally:
        conn.close()


# ROUTE 1: Root & Index Redirection
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


# ROUTE 2: User Registration (Signup)
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3:
            flash(
                "Validation Error: Username must be at least 3 characters long.",
                "danger",
            )
            return render_template("login.html", is_register=True)

        if len(password) < 6:
            flash(
                "Validation Error: Password must be at least 6 characters long.",
                "danger",
            )
            return render_template("login.html", is_register=True)

        hashed_password = hash_password(password)

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, hashed_password),
            )
            conn.commit()
            flash("Account created successfully! Please sign in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash(
                "Error: Username '" + username + "' is already taken. Please choose another.",
                "danger",
            )
            return render_template("login.html", is_register=True)
        finally:
            conn.close()

    return render_template("login.html", is_register=True)


# ROUTE 3: User Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        result = verify_login_security(username, password)

        if result == "LOGIN_SUCCESS":
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "SELECT user_id FROM users WHERE username = ?",
                    (username,),
                )
                user = cursor.fetchone()
            finally:
                conn.close()

            if user is None:
                flash("Invalid credentials. Please try again.", "danger")
                return render_template("login.html", is_register=False)

            session["user_id"] = user["user_id"]
            session["username"] = username
            flash("Welcome back, " + username + "! Session active.", "success")
            return redirect(url_for("dashboard"))

        if result == "ACCOUNT_LOCKED_OUT":
            flash(
                "Security Alert: Your account is locked. Please try again after 15 minutes.",
                "danger",
            )
        else:
            flash("Invalid username or password.", "danger")

    return render_template("login.html", is_register=False)


# ROUTE 4: Protected Dashboard
MARKET_BASKET = ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META"]


@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if "user_id" not in session:
        flash("Unauthorized access: Please log in first.", "danger")
        return redirect(url_for("login"))

    if request.method == "GET":
        ticker = request.args.get("ticker", "AAPL").strip().upper()
    else:
        ticker = request.form.get("ticker", "AAPL").strip().upper()

    market_payload = fetch_stock_data(ticker)

    if not market_payload["success"]:
        flash(market_payload.get("error", "Failed to retrieve data."), "danger")
        target_data = {
            "symbol": ticker,
            "current_price": 0.0,
            "currency": "USD",
            "close_prices": [],
            "labels": [],
            "sma_10": None,
            "rsi_14": 50.0,
            "regression": None,
        }
    else:
        prices = market_payload["close_prices"]
        timestamps = market_payload["timestamps"]

        date_labels = []
        for i in range(0, len(timestamps)):
            dt = datetime.fromtimestamp(timestamps[i])
            date_labels.append(dt.strftime("%b %d"))

        sma_val = calculate_sma(prices, 10)
        rsi_val = calculate_rsi(prices, 14)
        reg_val = calculate_linear_regression(prices, 7)

        target_data = {
            "symbol": market_payload["symbol"],
            "current_price": market_payload["current_price"],
            "currency": market_payload["currency"],
            "close_prices": prices,
            "labels": date_labels,
            "sma_10": sma_val,
            "rsi_14": rsi_val,
            "regression": reg_val,
        }

        triggered = evaluate_user_alerts(
            session["user_id"],
            market_payload["symbol"],
            market_payload["current_price"],
        )
        for i in range(0, len(triggered)):
            flash(triggered[i], "success")

    leaderboard_candidates = []
    for i in range(0, len(MARKET_BASKET)):
        sym = MARKET_BASKET[i]
        quote = fetch_stock_data(sym)
        if quote["success"] and len(quote["close_prices"]) >= 2:
            close_list = quote["close_prices"]
            last_idx = len(close_list) - 1
            prev_idx = len(close_list) - 2

            p_today = close_list[last_idx]
            p_yesterday = close_list[prev_idx]
            pct_change = round(((p_today - p_yesterday) / p_yesterday) * 100, 2)

            stock_record = {
                "symbol": sym,
                "daily_return_pct": pct_change,
                "price": p_today,
            }
            leaderboard_candidates.append(stock_record)

    sorted_basket = merge_sort_stocks(leaderboard_candidates)

    top_5_stocks = []
    limit = 5
    if len(sorted_basket) < limit:
        limit = len(sorted_basket)

    for i in range(0, limit):
        top_5_stocks.append(sorted_basket[i])

    user_alerts = get_user_alerts(session["user_id"])

    return render_template(
        "dashboard.html",
        stock=target_data,
        top_5=top_5_stocks,
        active_user=session.get("username"),
        alerts=user_alerts,
    )


# ROUTE 4B: Save Price Alert Trigger
@app.route("/set_alert", methods=["POST"])
def set_alert():
    if "user_id" not in session:
        flash("Unauthorized access: Please log in first.", "danger")
        return redirect(url_for("login"))

    raw_symbol = request.form.get("stock_symbol", "")
    stock_symbol = raw_symbol.strip().upper()

    raw_price = request.form.get("target_price", "")
    condition = request.form.get("condition", "").strip().upper()

    if stock_symbol == "":
        flash("Stock symbol is required to set an alert.", "danger")
        return redirect(url_for("dashboard"))

    if condition != "ABOVE" and condition != "BELOW":
        flash("Condition must be ABOVE or BELOW.", "danger")
        return redirect(url_for("dashboard", ticker=stock_symbol))

    try:
        target_price = float(raw_price)
    except ValueError:
        flash("Target price must be a valid number.", "danger")
        return redirect(url_for("dashboard", ticker=stock_symbol))

    if target_price <= 0:
        flash("Target price must be greater than $0.00.", "danger")
        return redirect(url_for("dashboard", ticker=stock_symbol))

    create_price_alert(
        session["user_id"],
        stock_symbol,
        round(target_price, 2),
        condition,
    )
    flash(
        "Price alert saved for "
        + stock_symbol
        + " ("
        + condition
        + " $"
        + str(round(target_price, 2))
        + ").",
        "success",
    )
    return redirect(url_for("dashboard", ticker=stock_symbol))


# ROUTE 4C: Delete Saved Price Alert
@app.route("/delete_alert/<int:alert_id>", methods=["POST"])
def delete_alert(alert_id):
    if "user_id" not in session:
        flash("Unauthorized access: Please log in first.", "danger")
        return redirect(url_for("login"))

    current_ticker = request.form.get("current_ticker", "AAPL").strip().upper()
    removed = delete_price_alert(alert_id, session["user_id"])
    if removed:
        flash("Price alert removed.", "info")
    else:
        flash("Alert could not be found.", "danger")

    return redirect(url_for("dashboard", ticker=current_ticker))


# ROUTE 5: Logout & Session Termination
@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)