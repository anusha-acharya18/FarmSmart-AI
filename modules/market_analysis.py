import os
import time
import sqlite3
import requests

from datetime import date, timedelta


# ==========================================================
# CONFIGURATION
# ==========================================================

BASE_URL = "https://api.agmarknet.gov.in/v1/"

PROJECT_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

DATABASE_PATH = os.path.join(
    PROJECT_DIR,
    "database",
    "farmsmart.db"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://agmarknet.gov.in",
    "Referer": "https://agmarknet.gov.in/"
}

TIMEOUT = 30
MAX_DAYS_BACK = 8


# ==========================================================
# API RESPONSE HELPER
# ==========================================================

def get_response_data(response):

    response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise ValueError("Unexpected AGMARKNET response.")

    return result


# ==========================================================
# GET COMMODITY ID
# ==========================================================

def get_commodity_id(session, crop_name):

    print(
        "Checking AGMARKNET commodity:",
        crop_name,
        flush=True
    )

    response = session.get(
        BASE_URL + "daily-price-arrival/filters",
        timeout=TIMEOUT
    )

    result = get_response_data(response)

    data = result.get("data", {})

    if not isinstance(data, dict):
        return None

    records = data.get("cmdt_data", [])

    if not isinstance(records, list):
        return None

    for item in records:

        if not isinstance(item, dict):
            continue

        name = str(
            item.get("cmdt_name", "")
        ).strip().lower()

        if name == crop_name.strip().lower():

            return item.get("cmdt_id")

    return None


# ==========================================================
# SAVE MARKET HISTORY
# ==========================================================

def save_market_history(markets):

    if not markets:
        return 0

    saved_count = 0

    try:

        with sqlite3.connect(
            DATABASE_PATH,
            timeout=30
        ) as connection:

            for market in markets:

                if not market.get("market_name"):
                    continue

                connection.execute(
                    """
                    INSERT INTO market_price_history (
                        crop_name,
                        market_name,
                        location,
                        state,
                        district,
                        variety,
                        grade,
                        price_per_quintal,
                        min_price,
                        max_price,
                        arrival_date,
                        source,
                        data_source_url
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                    ON CONFLICT (
                        crop_name,
                        market_name,
                        state,
                        variety,
                        grade,
                        arrival_date,
                        source
                    )

                    DO UPDATE SET
                        location = excluded.location,
                        district = excluded.district,
                        price_per_quintal =
                            excluded.price_per_quintal,
                        min_price = excluded.min_price,
                        max_price = excluded.max_price,
                        data_source_url =
                            excluded.data_source_url,
                        saved_at = CURRENT_TIMESTAMP
                    """,
                    (
                        market["crop_name"],
                        market["market_name"],
                        market.get("location") or "",
                        market.get("state") or "",
                        market.get("district") or "",
                        market.get("variety") or "",
                        market.get("grade") or "",
                        market["price_per_quintal"],
                        market.get("min_price"),
                        market.get("max_price"),
                        market["arrival_date"],
                        market.get("source", "AGMARKNET"),
                        market.get("data_source_url")
                    )
                )

                saved_count += 1

            connection.commit()

        print(
            "Market history saved:",
            saved_count,
            flush=True
        )

    except sqlite3.Error as error:

        print(
            "DATABASE SAVE ERROR:",
            str(error),
            flush=True
        )

    return saved_count
# ==========================================================
# FETCH MARKET RECORDS FOR A DATE
# ==========================================================

def fetch_markets_for_date(
    session,
    commodity_id,
    crop_name,
    report_date
):

    payload = {
        "dashboard": "market_details_sp",
        "commodity": [commodity_id],
        "date": report_date,
        "limit": 500,
        "page": 1,
        "format": "json"
    }

    response = session.post(
        BASE_URL + "dashboard-data/",
        json=payload,
        timeout=TIMEOUT
    )

    result = get_response_data(response)

    pagination = result.get("pagination") or {}

    if not isinstance(pagination, dict):
        pagination = {}

    try:

        total_pages = int(
            pagination.get("total_pages", 1)
        )

    except (ValueError, TypeError):

        total_pages = 1

    total_pages = max(1, min(total_pages, 20))

    all_markets = []

    for page in range(1, total_pages + 1):

        if page == 1:

            page_result = result

        else:

            time.sleep(1)

            payload["page"] = page

            page_response = session.post(
                BASE_URL + "dashboard-data/",
                json=payload,
                timeout=TIMEOUT
            )

            page_result = get_response_data(page_response)

        page_data = page_result.get("data", {})

        if isinstance(page_data, dict):

            records = page_data.get("records", [])

        elif isinstance(page_data, list):

            records = page_data

        else:

            records = []

        if not isinstance(records, list):
            continue

        print(
            "Processing page:",
            page,
            "Records:",
            len(records),
            flush=True
        )

        for item in records:

            if not isinstance(item, dict):
                continue

            status = str(
                item.get("status", "")
            ).strip().lower()

            if status and "reported" not in status:
                continue

            raw_price = (
                item.get("modal_price_wt")
                or item.get("modal_price")
            )

            try:

                price = float(
                    str(raw_price)
                    .replace(",", "")
                    .strip()
                )

            except (ValueError, TypeError):

                continue

            if price <= 0:
                continue

            market_name = str(
                item.get("mkt_name") or ""
            ).strip()

            if not market_name:
                continue

            all_markets.append({

                "crop_name": (
                    item.get("cmdt_name") or crop_name
                ),

                "market_name": market_name,

                "location": (
                    item.get("district_name") or ""
                ),

                "district": (
                    item.get("district_name") or ""
                ),

                "state": (
                    item.get("state_name") or ""
                ),

                "variety": (
                    item.get("variety_name") or ""
                ),

                "grade": (
                    item.get("grade") or ""
                ),

                "price_per_quintal": price,

                "min_price": None,

                "max_price": None,

                "arrival_date": report_date,

                "source": "AGMARKNET",

                "data_source_url": (
                    "https://agmarknet.gov.in/"
                ),

                "is_demo": False,

                "is_verified": False
            })

    return all_markets


# ==========================================================
# GET SAVED MARKET HISTORY
# ==========================================================

def get_saved_market_history(crop_name):

    print(
        "Checking saved market history:",
        crop_name,
        flush=True
    )

    if not os.path.exists(DATABASE_PATH):
        return []

    try:

        with sqlite3.connect(
            DATABASE_PATH,
            timeout=30
        ) as connection:

            connection.row_factory = sqlite3.Row

            rows = connection.execute(
                """
                SELECT
                    crop_name,
                    market_name,
                    location,
                    state,
                    district,
                    variety,
                    grade,
                    price_per_quintal,
                    min_price,
                    max_price,
                    arrival_date,
                    source,
                    data_source_url
                FROM market_price_history
                WHERE LOWER(TRIM(crop_name)) =
                      LOWER(TRIM(?))
                  AND price_per_quintal > 0
                ORDER BY arrival_date DESC,
                         price_per_quintal DESC
                LIMIT 100
                """,
                (crop_name,)
            ).fetchall()

            markets = []

            for row in rows:

                market = dict(row)

                market["is_demo"] = False

                market["is_verified"] = False

                markets.append(market)

            markets.sort(
                key=lambda item: float(
                    item.get("price_per_quintal") or 0
                ),
                reverse=True
            )

            print(
                "Saved market records:",
                len(markets),
                flush=True
            )

            return markets

    except sqlite3.Error as error:

        print(
            "DATABASE READ ERROR:",
            str(error),
            flush=True
        )

        return []
    # ==========================================================
# MAIN MARKET COMPARISON
# ==========================================================

def get_market_comparison(crop_name):

    print("\n====================================", flush=True)

    print(
        "MARKET COMPARISON STARTED",
        flush=True
    )

    print(
        "Selected crop:",
        crop_name,
        flush=True
    )

    print("====================================", flush=True)

    if not isinstance(crop_name, str):
        return []

    crop_name = crop_name.strip()

    if not crop_name:
        return []

    session = requests.Session()

    session.headers.update(HEADERS)

    try:

        commodity_id = get_commodity_id(
            session,
            crop_name
        )

        if commodity_id is None:

            print(
                "Commodity not found in AGMARKNET.",
                flush=True
            )

            return get_saved_market_history(crop_name)

        for days_back in range(MAX_DAYS_BACK):

            requested_date = (
                date.today() -
                timedelta(days=days_back)
            ).isoformat()

            print(
                "Checking market data:",
                requested_date,
                flush=True
            )

            markets = fetch_markets_for_date(
                session,
                commodity_id,
                crop_name,
                requested_date
            )

            print(
                "Market records found:",
                len(markets),
                flush=True
            )

            if markets:

                markets.sort(
                    key=lambda item: item[
                        "price_per_quintal"
                    ],
                    reverse=True
                )

                save_market_history(markets)

                print(
                    "LIVE MARKET COMPARISON COMPLETED",
                    flush=True
                )

                return markets

        print(
            "No recent live records found.",
            flush=True
        )

        return get_saved_market_history(crop_name)

    except requests.RequestException as error:

        print(
            "AGMARKNET CONNECTION ERROR:",
            str(error),
            flush=True
        )

        return get_saved_market_history(crop_name)

    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError
    ) as error:

        print(
            "AGMARKNET RESPONSE ERROR:",
            str(error),
            flush=True
        )

        return get_saved_market_history(crop_name)

    except Exception as error:

        print(
            "UNEXPECTED MARKET COMPARISON ERROR:",
            repr(error),
            flush=True
        )

        return get_saved_market_history(crop_name)

    finally:

        session.close()