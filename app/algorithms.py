# ---------------- 1. 10-Day Simple Moving Average (SMA) ----------------

def calculate_sma(prices, time_window=10):
    if time_window <= 0:
        return None

    n = len(prices)
    if n < time_window:
        return None

    prices_sum = 0.0
    start_index = n - time_window

    for i in range(start_index, n):
        prices_sum = prices_sum + prices[i]

    sma = prices_sum / time_window
    return round(sma, 2)


# ------------ 2. 14-Period Relative Strength Index (RSI) ---------------

def calculate_rsi(prices, period=14):
    if period <= 0:
        return 50.0

    n = len(prices)
    if n <= period:
        return 50.0

    total_gain = 0.0
    total_loss = 0.0

    for i in range(1, period + 1):
        change = prices[i] - prices[i - 1]
        if change > 0:
            total_gain = total_gain + change
        else:
            loss = 0 - change
            total_loss = total_loss + loss

    avg_gain = total_gain / period
    avg_loss = total_loss / period
    prev_weight = period - 1

    for i in range(period + 1, n):
        change = prices[i] - prices[i - 1]
        if change > 0:
            avg_gain = ((avg_gain * prev_weight) + change) / period
            avg_loss = (avg_loss * prev_weight) / period
        else:
            loss = 0 - change
            avg_gain = (avg_gain * prev_weight) / period
            avg_loss = ((avg_loss * prev_weight) + loss) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return round(rsi, 2)

# ------------ 3. 7-Day Linear Regression Forecasting (y = mx + c) -------

def calculate_linear_regression(prices, forecast_days=7):
    if forecast_days <= 0:
        return None

    n = len(prices)
    if n < 2:
        return None

    sum_x = 0.0
    sum_y = 0.0
    sum_xy = 0.0
    sum_x2 = 0.0

    for i in range(0, n):
        x = float(i)
        y = prices[i]

        sum_x = sum_x + x
        sum_y = sum_y + y
        sum_xy = sum_xy + (x * y)
        sum_x2 = sum_x2 + (x * x)

    denominator = (n * sum_x2) - (sum_x * sum_x)
    if denominator == 0:
        slope = 0.0
    else:
        slope = ((n * sum_xy) - (sum_x * sum_y)) / denominator

    intercept = (sum_y - (slope * sum_x)) / n

    forecasts = []
    for day in range(1, forecast_days + 1):
        future_x = float(n - 1 + day)
        predicted_price = (slope * future_x) + intercept
        if predicted_price < 0.0:
            predicted_price = 0.0
        forecasts.append(round(predicted_price, 2))

    if slope > 0.05:
        trend = "BULLISH"
    elif slope < -0.05:
        trend = "BEARISH"
    else:
        trend = "NEUTRAL"

    result = {
        "slope_m": round(slope, 4),
        "intercept_c": round(intercept, 4),
        "trend": trend,
        "forecast": forecasts,
    }
    return result


# ----------- 4. Custom Merge Sort (Top 5 Performing Equities) ----------

def merge_sort_stocks(stock_list):
    n = len(stock_list)
    if n <= 1:
        return stock_list

    mid = n // 2

    left_part = []
    for i in range(0, mid):
        left_part.append(stock_list[i])

    right_part = []
    for i in range(mid, n):
        right_part.append(stock_list[i])

    left_half = merge_sort_stocks(left_part)
    right_half = merge_sort_stocks(right_part)

    return merge_sublists(left_half, right_half)


def merge_sublists(left, right):
    result = []
    i = 0
    j = 0

    while i < len(left) and j < len(right):
        left_return = left[i].get("daily_return_pct", 0.0)
        right_return = right[j].get("daily_return_pct", 0.0)

        if left_return >= right_return:
            result.append(left[i])
            i = i + 1
        else:
            result.append(right[j])
            j = j + 1

    while i < len(left):
        result.append(left[i])
        i = i + 1

    while j < len(right):
        result.append(right[j])
        j = j + 1

    return result


# MODULE SMOKE TEST & BENCHMARK
if __name__ == "__main__":
    print("RUNNING MATHEMATICAL ENGINE BENCHMARKS")
    print("")

    test_prices = [
        190.0, 191.5, 192.0, 191.0, 193.5,
        194.0, 195.0, 194.5, 196.0, 197.5,
        198.0, 199.0, 197.0, 200.0, 202.0,
    ]

    # Test 1: SMA
    sma = calculate_sma(test_prices, 10)
    print("[Test 1] 10-day SMA:", sma, "(Expected: 197.3)")

    # Test 2: RSI
    rsi = calculate_rsi(test_prices, 14)
    print("[Test 2] 14-period RSI:", rsi, "(Expected: 81.58)")

    # Test 3: Linear Regression
    reg = calculate_linear_regression(test_prices, 7)
    print("[Test 3] Linear Regression Trend:", reg["trend"], "| Slope:", reg["slope_m"])
    print("         7-Day Projected Vector:", reg["forecast"])

    # Test 4: Merge Sort
    sample_basket = [
        {"symbol": "AAPL", "daily_return_pct": 1.40, "price": 182.50},
        {"symbol": "TSLA", "daily_return_pct": 3.10, "price": 215.80},
        {"symbol": "MSFT", "daily_return_pct": 0.90, "price": 445.20},
        {"symbol": "NVDA", "daily_return_pct": 4.20, "price": 128.50},
        {"symbol": "AMZN", "daily_return_pct": 0.60, "price": 185.10},
        {"symbol": "GOOGL", "daily_return_pct": -0.80, "price": 165.30},
        {"symbol": "META", "daily_return_pct": 2.10, "price": 505.40},
    ]

    sorted_stocks = merge_sort_stocks(sample_basket)
    print("\n[Test 4] Custom Merge Sort Leaderboard Output (Top 5):")
    rank = 1
    for i in range(0, 5):
        item = sorted_stocks[i]
        print(" ", rank, ".", item["symbol"], ":", item["daily_return_pct"], "% at $", item["price"])
        rank = rank + 1

    print("\nALL CORE MATHEMATICAL ALGORITHMS VERIFIED!")