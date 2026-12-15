import json
import time
import urllib.error
import urllib.request

API_BASE_URL = "https://query1.finance.yahoo.com/v8/finance/chart/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# Lightweight 60-second in-memory cache to avoid redundant network requests
CACHE_TTL_SECONDS = 60.0
QUOTE_CACHE = {}


def is_valid_ticker_format(ticker):
    if len(ticker) == 0 or len(ticker) > 15:
        return False

    allowed_extra = ".-^"
    for i in range(0, len(ticker)):
        ch = ticker[i]
        is_alpha_num = ("A" <= ch <= "Z") or ("0" <= ch <= "9")
        if not is_alpha_num and ch not in allowed_extra:
            return False

    return True


# ----------------------- Part 1: Fetch Stock Data -----------------------
def fetch_stock_data(stock_name, use_cache=True):
    clean_stock_name = stock_name.strip().upper()

    if not is_valid_ticker_format(clean_stock_name):
        return {
            "success": False,
            "error": "Invalid ticker symbol format: '" + clean_stock_name + "'.",
        }

    now = time.time()
    if use_cache and clean_stock_name in QUOTE_CACHE:
        cached_entry = QUOTE_CACHE[clean_stock_name]
        if (now - cached_entry["stored_at"]) < CACHE_TTL_SECONDS:
            return cached_entry["payload"]

    target_url = API_BASE_URL + clean_stock_name + "?range=1mo&interval=1d"

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    req = urllib.request.Request(target_url, headers=headers)

    try:
        response = urllib.request.urlopen(req, timeout=5.0)
        if response.status != 200:
            response.close()
            return {
                "success": False,
                "error": "Server returned error code " + str(response.status),
            }

        raw_bytes = response.read()
        response.close()

        raw_text = raw_bytes.decode("utf-8")
        data = json.loads(raw_text)

        parsed = parse_market_payload(clean_stock_name, data)
        if parsed["success"]:
            QUOTE_CACHE[clean_stock_name] = {
                "stored_at": time.time(),
                "payload": parsed,
            }
        return parsed

    except urllib.error.HTTPError as http_err:
        return {
            "success": False,
            "error": "HTTP " + str(http_err.code) + ": Ticker not found or API rejected",
        }
    except urllib.error.URLError:
        return {
            "success": False,
            "error": "Network connectivity error: Please check your internet connection",
        }
    except TimeoutError:
        return {
            "success": False,
            "error": "Server took too long to answer (> 5.0 seconds).",
        }
    except Exception as e:
        return {
            "success": False,
            "error": "Unexpected error: " + str(e),
        }


# ----------------------- Part 2: Clean & Format JSON -----------------------
def parse_market_payload(symbol, raw_json):
    try:
        if "chart" not in raw_json:
            return {
                "success": False,
                "error": "Malformed API structure: Missing chart data.",
            }

        chart_data = raw_json["chart"]
        result = chart_data.get("result")

        if result is None or len(result) == 0:
            return {
                "success": False,
                "error": "Symbol '" + symbol + "' does not exist or has no trading history.",
            }

        first_result = result[0]
        meta = first_result.get("meta", {})
        indicators = first_result.get("indicators", {})
        quote_list = indicators.get("quote", [])

        if len(quote_list) == 0:
            return {
                "success": False,
                "error": "No quote data available for " + symbol,
            }

        quote = quote_list[0]
        raw_timestamps = first_result.get("timestamp", [])
        raw_close_prices = quote.get("close", [])

        # Filter out None/null values caused by weekends and holidays
        cleaned_timestamps = []
        cleaned_prices = []

        limit = len(raw_timestamps)
        if len(raw_close_prices) < limit:
            limit = len(raw_close_prices)

        for i in range(0, limit):
            ts = raw_timestamps[i]
            price = raw_close_prices[i]

            if price is not None and (type(price) == int or type(price) == float):
                cleaned_timestamps.append(ts)
                cleaned_prices.append(round(float(price), 2))

        # RSI with period 14 needs at least 15 prices to make 14 price changes
        if len(cleaned_prices) < 15:
            return {
                "success": False,
                "error": "Insufficient trading days available for " + symbol + ". Minimum 15 required, found " + str(len(cleaned_prices)) + ".",
            }

        currency = "USD"
        if "currency" in meta:
            currency = meta["currency"]

        last_index = len(cleaned_prices) - 1
        current_price = cleaned_prices[last_index]

        return {
            "success": True,
            "symbol": symbol,
            "currency": currency,
            "current_price": current_price,
            "timestamps": cleaned_timestamps,
            "close_prices": cleaned_prices,
            "data_points_count": len(cleaned_prices),
        }

    except KeyError as key_err:
        return {
            "success": False,
            "error": "Malformed API structure: Missing expected field " + str(key_err),
        }
    except Exception as err:
        return {
            "success": False,
            "error": "Data parsing exception: " + str(err),
        }


# ----------------------- Part 3: Live Stopwatch Smoke Test -----------------------
if __name__ == "__main__":
    # Test Case 1: Valid Stock Symbol
    target_ticker = "AAPL"
    start_time = time.perf_counter()
    result_valid = fetch_stock_data(target_ticker, use_cache=False)
    elapsed_ms = (time.perf_counter() - start_time) * 1000

    print("\n[Test 1] Valid Symbol Test:", target_ticker)
    print(" -> Latency:", round(elapsed_ms, 2), "ms (Target Success Criteria SC2: < 500 ms)")
    if result_valid["success"]:
        print(" -> Status : SUCCESS")
        print(" -> Current Price : $" + str(result_valid["current_price"]), result_valid["currency"])
        print(" -> Cleaned Points:", result_valid["data_points_count"], "trading days extracted")
        print(" -> Sample Prices :", result_valid["close_prices"][-5:])
    else:
        print(" -> Status : FAILED")

    # Test Case 2: Invalid Stock Symbol
    invalid_ticker = "INVALID_TICKER_999"
    result_invalid = fetch_stock_data(invalid_ticker, use_cache=False)
    print("\n[Test 2] Erroneous Symbol Test:", invalid_ticker)
    print(" -> Handled Gracefully:", not result_invalid["success"])
    print(" -> Error Message     :", result_invalid.get("error"))

    print("\nALL DATA PARSER TESTS EXECUTED!")