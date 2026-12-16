import requests
import time
import math

from datetime import date, timedelta

from modules.market_analysis import (
    BASE_URL,
    HEADERS,
    TIMEOUT,
    get_commodity_id,
    save_market_history
)


# ==========================================
# CONFIGURATION
# ==========================================

DEFAULT_CROP = "Tomato"
DEFAULT_DAYS = 90

MAX_RETRIES = 3
PAGE_DELAY = 1.6
RETRY_DELAY = 3

API_ENDPOINT = BASE_URL + "dashboard-data/"


# ==========================================
# CUSTOM FETCH ERROR
# ==========================================

class HistoricalFetchError(Exception):
    """Raised when historical data cannot be fetched correctly."""
    pass


# ==========================================
# FETCH ONE API PAGE WITH RETRIES
# ==========================================

def fetch_api_page(session, payload, report_date, page):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = session.post(
                API_ENDPOINT,
                json=payload,
                timeout=TIMEOUT
            )

            response.raise_for_status()

            result = response.json()

            if not isinstance(result, dict):

                raise HistoricalFetchError(
                    f"Invalid API response for {report_date}, page {page}"
                )

            return result

        except requests.RequestException as error:

            print(
                f"Date {report_date}, page {page}, "
                f"attempt {attempt}/{MAX_RETRIES} failed: {error}",
                flush=True
            )

            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)

        except ValueError as error:

            print(
                f"Invalid JSON for {report_date}, page {page}: {error}",
                flush=True
            )

            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)

    raise HistoricalFetchError(
        f"Unable to fetch date {report_date}, page {page}"
    )


# ==========================================
# VALIDATE API RESPONSE
# ==========================================

def get_records_from_response(result, report_date, page):

    data = result.get("data")

    if not isinstance(data, dict):

        raise HistoricalFetchError(
            f"Invalid data structure for {report_date}, page {page}"
        )

    records = data.get("records")

    if not isinstance(records, list):

        raise HistoricalFetchError(
            f"Invalid records structure for {report_date}, page {page}"
        )

    return records


# ==========================================
# FETCH HISTORICAL RECORDS FOR ONE DATE
# ==========================================

def fetch_historical_records(
    session,
    commodity_id,
    crop_name,
    report_date
):

    all_markets = []

    payload = {
        "dashboard": "market_details_sp",
        "commodity": [commodity_id],
        "date": report_date,
        "limit": 500,
        "page": 1,
        "format": "json"
    }

    # Fetch first page.

    first_result = fetch_api_page(
        session,
        payload,
        report_date,
        1
    )

    pagination = first_result.get("pagination")

    if not isinstance(pagination, dict):

        raise HistoricalFetchError(
            f"Missing pagination information for {report_date}"
        )

    try:

        total_pages = int(
            pagination.get("total_pages", 1)
        )

    except (ValueError, TypeError):

        raise HistoricalFetchError(
            f"Invalid pagination information for {report_date}"
        )

    if total_pages < 1:

        raise HistoricalFetchError(
            f"Invalid page count for {report_date}"
        )

    if total_pages > 1000:

        raise HistoricalFetchError(
            f"Unexpectedly large page count for {report_date}"
        )

    print(
        f"{report_date} - Total pages: {total_pages}",
        flush=True
    )

    # Process every page.

    for page in range(1, total_pages + 1):

        if page == 1:

            page_result = first_result

        else:

            time.sleep(PAGE_DELAY)

            payload["page"] = page

            page_result = fetch_api_page(
                session,
                payload,
                report_date,
                page
            )

        records = get_records_from_response(
            page_result,
            report_date,
            page
        )

        print(
            f"{report_date} - Page {page}: "
            f"{len(records)} records",
            flush=True
        )

        # Process individual market records.

        for item in records:

            if not isinstance(item, dict):
                continue

            if item.get("status") != "Reported Markets":
                continue

            market_name = item.get("mkt_name", "")

            if not isinstance(market_name, str):
                continue

            market_name = market_name.strip()

            if not market_name:
                continue

            raw_price = item.get("modal_price_wt")

            try:

                price = float(
                    str(raw_price).replace(",", "").strip()
                )

            except (ValueError, TypeError):
                continue

            if not math.isfinite(price) or price <= 0:
                continue

            record_crop = item.get("cmdt_name", crop_name)

            if not isinstance(record_crop, str):
                record_crop = crop_name

            record_crop = record_crop.strip()

            if not record_crop:
                record_crop = crop_name

            district = item.get("district_name", "")
            state = item.get("state_name", "")

            if not isinstance(district, str):
                district = ""

            if not isinstance(state, str):
                state = ""

            all_markets.append({

                "crop_name": record_crop,

                "market_name": market_name,

                "location": district,

                "district": district,

                "state": state,

                "variety": "",

                "grade": "",

                "price_per_quintal": price,

                "min_price": None,

                "max_price": None,

                # Requested date from the API payload.
                # Not independently verified against a record date.

                "arrival_date": report_date,

                "source": "AGMARKNET",

                "data_source_url": (
                    "https://agmarknet.gov.in/"
                )

            })

    return all_markets


# ==========================================
# COLLECT HISTORICAL PRICES
# ==========================================

def collect_historical_prices(
    crop_name=DEFAULT_CROP,
    days=DEFAULT_DAYS
):

    print("\n====================================")
    print("HISTORICAL PRICE COLLECTION STARTED")
    print("====================================")

    # Validate input.

    if not isinstance(days, int) or isinstance(days, bool) or days < 1:

        print("Invalid collection period.")
        return

    if days > 365:

        print("Maximum collection period is 365 days.")
        return

    if not isinstance(crop_name, str) or not crop_name.strip():

        print("Invalid crop name.")
        return

    crop_name = crop_name.strip()

    print("Crop:", crop_name)
    print("Requested days:", days)

    print("====================================\n")

    session = requests.Session()
    session.headers.update(HEADERS)

    all_historical_markets = []

    successful_dates = 0
    empty_dates = 0
    failed_dates = 0

    saved_count = 0

    try:

        # ==================================
        # GET COMMODITY ID
        # ==================================

        print("Finding commodity:", crop_name)

        commodity_id = get_commodity_id(
            session,
            crop_name
        )

        if commodity_id is None:

            print(
                "Commodity not found:",
                crop_name
            )

            return

        print("Commodity ID:", commodity_id)

        # ==================================
        # DATE RANGE
        # ==================================

        end_date = date.today() - timedelta(days=1)

        start_date = (
            end_date - timedelta(days=days - 1)
        )

        print("\nStart date:", start_date)
        print("End date:", end_date)

        current_date = start_date

        # ==================================
        # FETCH EACH DATE
        # ==================================

        while current_date <= end_date:

            report_date = current_date.isoformat()

            print("\n------------------------------------")
            print("Fetching date:", report_date)
            print("------------------------------------")

            try:

                daily_records = fetch_historical_records(
                    session,
                    commodity_id,
                    crop_name,
                    report_date
                )

                record_count = len(daily_records)

                print(
                    "Valid market records:",
                    record_count,
                    flush=True
                )

                if record_count > 0:

                    successful_dates += 1

                    all_historical_markets.extend(
                        daily_records
                    )

                else:

                    empty_dates += 1

                    print(
                        "No valid records for:",
                        report_date
                    )

            except HistoricalFetchError as error:

                failed_dates += 1

                print(
                    "Historical fetch error:",
                    error,
                    flush=True
                )

            except requests.RequestException as error:

                failed_dates += 1

                print(
                    "Connection error:",
                    report_date,
                    error,
                    flush=True
                )

            except Exception as error:

                failed_dates += 1

                print(
                    "Unexpected date error:",
                    report_date,
                    error,
                    flush=True
                )

            current_date += timedelta(days=1)

        # ==================================
        # FETCH SUMMARY
        # ==================================

        print("\n====================================")
        print("HISTORICAL FETCH COMPLETED")
        print("====================================")

        print("Requested days:", days)
        print("Dates with records:", successful_dates)
        print("Dates without records:", empty_dates)
        print("Dates with errors:", failed_dates)

        print(
            "Total records fetched:",
            len(all_historical_markets)
        )

        print("====================================")

        # ==================================
        # SAVE DATABASE RECORDS
        # ==================================

        if not all_historical_markets:

            print(
                "\nNo historical records available to save."
            )

            return

        print(
            "\nSaving records to existing database..."
        )

        saved_count = save_market_history(
            all_historical_markets
        )

        # ==================================
        # FINAL RESULT
        # ==================================

        print("\n====================================")
        print("HISTORICAL COLLECTION RESULT")
        print("====================================")

        print("Crop:", crop_name)
        print("Requested days:", days)

        print(
            "Dates with records:",
            successful_dates
        )

        print(
            "Dates without records:",
            empty_dates
        )

        print(
            "Dates with errors:",
            failed_dates
        )

        print(
            "Records processed:",
            len(all_historical_markets)
        )

        print(
            "Records saved/updated:",
            saved_count
        )

        print("====================================")

    except requests.RequestException as error:

        print(
            "\nAGMARKNET connection error:",
            error
        )

    except Exception as error:

        print(
            "\nUnexpected error:",
            error
        )

    finally:

        session.close()

        print(
            "\nHistorical collection session closed."
        )


# ==========================================
# MAIN EXECUTION
# ==========================================

if __name__ == "__main__":

    collect_historical_prices(
        crop_name=DEFAULT_CROP,
        days=DEFAULT_DAYS
    )