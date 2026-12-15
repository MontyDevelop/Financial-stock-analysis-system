import os
import sys
import tempfile
import time
import unittest

# Ensure the app/ folder can be imported cleanly from the project root
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(PROJECT_ROOT, "app")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import algorithms
import app as flask_module
import data_parser
import database


class StockAnalyticsSystemTestSuite(unittest.TestCase):
    def setUp(self):
        # Create an isolated temporary SQLite database for every test
        self.temp_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_fd)

        self.original_db_name = database.DB_NAME
        database.DB_NAME = self.temp_db_path
        database.init_db()

        flask_module.app.config["TESTING"] = True
        flask_module.app.secret_key = "test_secret_key_for_nea_suite"
        self.client = flask_module.app.test_client()

    def tearDown(self):
        database.DB_NAME = self.original_db_name
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except PermissionError:
                pass

    # -------------------------------------------------------------------------
    # SECTION A: Pure-Python Mathematical & Sorting Algorithms (SC4, SC7)
    # -------------------------------------------------------------------------
    def test_01_sma_normal_and_boundaries(self):
        prices = [
            190.0, 191.5, 192.0, 191.0, 193.5,
            194.0, 195.0, 194.5, 196.0, 197.5,
            198.0, 199.0, 197.0, 200.0, 202.0,
        ]
        # Normal 10-day SMA
        self.assertEqual(algorithms.calculate_sma(prices, 10), 197.3)
        # Exact boundary (10 items)
        exact_10 = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
        self.assertEqual(algorithms.calculate_sma(exact_10, 10), 55.0)
        # Short list boundary & empty list
        self.assertIsNone(algorithms.calculate_sma([100.0, 105.0], 10))
        self.assertIsNone(algorithms.calculate_sma([], 10))
        # Invalid zero/negative window guard
        self.assertIsNone(algorithms.calculate_sma(prices, 0))
        self.assertIsNone(algorithms.calculate_sma(prices, -3))

    def test_02_rsi_normal_and_boundaries(self):
        prices = [
            190.0, 191.5, 192.0, 191.0, 193.5,
            194.0, 195.0, 194.5, 196.0, 197.5,
            198.0, 199.0, 197.0, 200.0, 202.0,
        ]
        # Normal 14-period RSI (15 prices = 14 changes)
        self.assertEqual(algorithms.calculate_rsi(prices, 14), 81.58)
        # Boundary: too short (14 prices = only 13 changes) and empty list
        self.assertEqual(algorithms.calculate_rsi(prices[:14], 14), 50.0)
        self.assertEqual(algorithms.calculate_rsi([], 14), 50.0)
        # Boundary: zero losses -> 100.0
        strictly_rising = [10.0 + float(i) for i in range(0, 16)]
        self.assertEqual(algorithms.calculate_rsi(strictly_rising, 14), 100.0)
        # Custom period check (verifies non-hardcoded period - 1 / period)
        custom_rsi = algorithms.calculate_rsi(prices, 7)
        self.assertTrue(0.0 <= custom_rsi <= 100.0)

    def test_03_linear_regression_normal_and_boundaries(self):
        prices = [
            190.0, 191.5, 192.0, 191.0, 193.5,
            194.0, 195.0, 194.5, 196.0, 197.5,
            198.0, 199.0, 197.0, 200.0, 202.0,
        ]
        reg = algorithms.calculate_linear_regression(prices, 7)
        self.assertEqual(reg["trend"], "BULLISH")
        self.assertEqual(reg["slope_m"], 0.7625)
        self.assertEqual(len(reg["forecast"]), 7)
        self.assertEqual(reg["forecast"], [201.5, 202.26, 203.03, 203.79, 204.55, 205.31, 206.07])

        # Flat neutral line
        flat = algorithms.calculate_linear_regression([100.0, 100.0, 100.0], 3)
        self.assertEqual(flat["trend"], "NEUTRAL")
        self.assertEqual(flat["slope_m"], 0.0)
        self.assertEqual(flat["forecast"], [100.0, 100.0, 100.0])

        # Steep bearish clamp at $0.00
        steep_drop = algorithms.calculate_linear_regression([10.0, 2.0], 3)
        self.assertEqual(steep_drop["trend"], "BEARISH")
        self.assertEqual(steep_drop["forecast"], [0.0, 0.0, 0.0])

        # Insufficient points & invalid horizon
        self.assertIsNone(algorithms.calculate_linear_regression([150.0], 7))
        self.assertIsNone(algorithms.calculate_linear_regression([], 7))
        self.assertIsNone(algorithms.calculate_linear_regression(prices, 0))

    def test_04_merge_sort_descending_and_stability(self):
        basket = [
            {"symbol": "AAPL", "daily_return_pct": 1.40, "price": 182.50},
            {"symbol": "TSLA", "daily_return_pct": 3.10, "price": 215.80},
            {"symbol": "MSFT", "daily_return_pct": 0.90, "price": 445.20},
            {"symbol": "NVDA", "daily_return_pct": 4.20, "price": 128.50},
            {"symbol": "AMZN", "daily_return_pct": 0.60, "price": 185.10},
            {"symbol": "GOOGL", "daily_return_pct": -0.80, "price": 165.30},
            {"symbol": "META", "daily_return_pct": 2.10, "price": 505.40},
        ]
        sorted_list = algorithms.merge_sort_stocks(basket)
        symbols = [item["symbol"] for item in sorted_list]
        self.assertEqual(symbols, ["NVDA", "TSLA", "META", "AAPL", "MSFT", "AMZN", "GOOGL"])

        # Stability test on tied returns
        tied = [
            {"symbol": "FIRST", "daily_return_pct": 2.5},
            {"symbol": "SECOND", "daily_return_pct": 2.5},
        ]
        sorted_tied = algorithms.merge_sort_stocks(tied)
        self.assertEqual([x["symbol"] for x in sorted_tied], ["FIRST", "SECOND"])

        # Empty & single-element edge cases
        self.assertEqual(algorithms.merge_sort_stocks([]), [])
        self.assertEqual(len(algorithms.merge_sort_stocks([basket[0]])), 1)

    # -------------------------------------------------------------------------
    # SECTION B: Data Parser & Cleansing Engine (SC2)
    # -------------------------------------------------------------------------
    def test_05_data_parser_holiday_cleansing_and_validation(self):
        sample_raw_json = {
            "chart": {
                "result": [
                    {
                        "meta": {"currency": "USD"},
                        "timestamp": [1700000000 + (i * 86400) for i in range(18)],
                        "indicators": {
                            "quote": [
                                {
                                    "close": [
                                        190.123, None, 191.456, 192.0, None,
                                        193.5, 194.0, 195.0, 194.5, 196.0,
                                        197.5, 198.0, 199.0, 197.0, 200.0,
                                        201.25, 202.5, 203.75,
                                    ]
                                }
                            ]
                        },
                    }
                ]
            }
        }
        parsed = data_parser.parse_market_payload("AAPL", sample_raw_json)
        self.assertTrue(parsed["success"])
        self.assertEqual(parsed["data_points_count"], 16)
        self.assertEqual(parsed["close_prices"][0], 190.12)
        self.assertEqual(parsed["current_price"], 203.75)

        bad_format = data_parser.fetch_stock_data("AAPL; DROP TABLE users;")
        self.assertFalse(bad_format["success"])
        self.assertIn("Invalid ticker symbol format", bad_format["error"])

    # -------------------------------------------------------------------------
    # SECTION C: Database 3NF Integrity, PBKDF2, Lockout & Alerts (SC1, SC3, SC6)
    # -------------------------------------------------------------------------
    def test_06_password_hashing_and_verification(self):
        pw = "SecurePass123!"
        h1 = database.hash_password(pw)
        h2 = database.hash_password(pw)

        self.assertNotEqual(h1, h2)
        self.assertTrue(h1.startswith("100000$"))
        self.assertTrue(database.verify_password(h1, pw))
        self.assertFalse(database.verify_password(h1, "WrongPassword!"))

    def test_07_registration_lockout_and_sql_injection_defence(self):
        # T2: Short username rejected
        res_short = self.client.post(
            "/register",
            data={"username": "ab", "password": "SecurePass123!"},
        )
        self.assertIn(b"Username must be at least 3 characters", res_short.data)

        # T1: Normal registration
        res_ok = self.client.post(
            "/register",
            data={"username": "trader1", "password": "SecurePass123!"},
            follow_redirects=True,
        )
        self.assertIn(b"Account created successfully", res_ok.data)

        # SC3: SQL Injection attempt in login form
        res_sqli = self.client.post(
            "/login",
            data={"username": "' OR '1'='1", "password": "' OR '1'='1"},
        )
        self.assertIn(b"Invalid username or password", res_sqli.data)

        # T3: 3 consecutive wrong passwords trigger 15-minute lockout
        for _ in range(3):
            res_fail = self.client.post(
                "/login",
                data={"username": "trader1", "password": "WrongPassword!"},
            )
        self.assertIn(b"Your account is locked", res_fail.data)

        conn = database.get_db_connection()
        try:
            user_row = conn.execute("SELECT * FROM users WHERE username = 'trader1'").fetchone()
            self.assertEqual(user_row["failed_attempts"], 3)
            self.assertIsNotNone(user_row["lockout_until"])
        finally:
            conn.close()

    def test_08_price_alerts_persistence_trigger_and_cascade(self):
        self.client.post("/register", data={"username": "alexa_inv", "password": "Invest2026!"})
        self.client.post("/login", data={"username": "alexa_inv", "password": "Invest2026!"})

        # T8b: Invalid negative price rejected
        res_neg = self.client.post(
            "/set_alert",
            data={"stock_symbol": "TSLA", "target_price": "-50", "condition": "ABOVE"},
            follow_redirects=True,
        )
        self.assertIn(b"Target price must be greater than $0.00", res_neg.data)

        # T8: Valid alert saved with high target ($99999.00) so it stays Active (1) initially
        res_save = self.client.post(
            "/set_alert",
            data={"stock_symbol": "TSLA", "target_price": "99999.00", "condition": "ABOVE"},
            follow_redirects=True,
        )
        self.assertIn(b"Price alert saved for TSLA", res_save.data)

        conn = database.get_db_connection()
        try:
            user_row = conn.execute("SELECT user_id FROM users WHERE username = 'alexa_inv'").fetchone()
            user_id = user_row["user_id"]

            alerts = database.get_user_alerts(user_id)
            self.assertEqual(len(alerts), 1)
            self.assertEqual(alerts[0]["is_active"], 1)

            # SC6: Trigger evaluation when price crosses target ($100000.00 >= $99999.00)
            triggered = database.evaluate_user_alerts(user_id, "TSLA", 100000.00)
            self.assertEqual(len(triggered), 1)
            updated_alerts = database.get_user_alerts(user_id)
            self.assertEqual(updated_alerts[0]["is_active"], 0)

            # SC3: ON DELETE CASCADE removes alerts when parent user is deleted
            conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
            conn.commit()
            remaining_alerts = conn.execute("SELECT * FROM alerts").fetchall()
            self.assertEqual(len(remaining_alerts), 0)
        finally:
            conn.close()

    def test_09_protected_dashboard_redirect(self):
        res = self.client.get("/dashboard", follow_redirects=True)
        self.assertIn(b"Unauthorized access: Please log in first.", res.data)


if __name__ == "__main__":
    print("=" * 72)
    print("FINANCIAL STOCK ANALYTICS SYSTEM - AUTOMATED VERIFICATION SUITE")
    print("=" * 72)
    unittest.main(verbosity=2)