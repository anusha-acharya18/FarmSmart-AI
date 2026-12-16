import sqlite3

DB_PATH = "database/farmsmart.db"

def main():
    conn = sqlite3.connect(DB_PATH)

    print("\n========== FARM SMART AI: DATA QUALITY REPORT ==========\n")

    # 1. Overall Tomato records
    total = conn.execute("""
        SELECT COUNT(*)
        FROM market_price_history
        WHERE LOWER(TRIM(crop_name)) = 'tomato'
    """).fetchone()[0]

    print("Total Tomato records:", total)

    # 2. Suspicious low-price records
    print("\n--- LOW PRICE RECORDS BY MARKET ---")

    rows = conn.execute("""
        SELECT market_name, state, COUNT(*),
               MIN(price_per_quintal), MAX(price_per_quintal)
        FROM market_price_history
        WHERE LOWER(TRIM(crop_name)) = 'tomato'
        AND price_per_quintal > 0
        AND price_per_quintal <= 100
        GROUP BY market_name, state
        ORDER BY COUNT(*) DESC
    """).fetchall()

    for row in rows:
        print(row)

    # 3. Incomplete price records
    incomplete = conn.execute("""
        SELECT COUNT(*)
        FROM market_price_history
        WHERE LOWER(TRIM(crop_name)) = 'tomato'
        AND (
            min_price IS NULL
            OR max_price IS NULL
            OR variety IS NULL
            OR TRIM(variety) = ''
        )
    """).fetchone()[0]

    print("\nIncomplete records:", incomplete)

    # 4. Daily price comparison
    print("\n--- DAILY AVERAGE COMPARISON ---")

    daily_rows = conn.execute("""
        SELECT
            arrival_date,
            ROUND(AVG(price_per_quintal), 2),
            ROUND(AVG(
                CASE
                    WHEN market_name != 'Patti APMC'
                    THEN price_per_quintal
                END
            ), 2),
            COUNT(*)
        FROM market_price_history
        WHERE LOWER(TRIM(crop_name)) = 'tomato'
        AND price_per_quintal > 0
        GROUP BY arrival_date
        ORDER BY arrival_date
    """).fetchall()

    print("DATE | ORIGINAL AVG | WITHOUT PATTI | RECORDS")

    for row in daily_rows:
        print(*row, sep=" | ")

    print("\nTotal distinct dates:", len(daily_rows))

    print("\n========== REPORT COMPLETED ==========")

    conn.close()


if __name__ == "__main__":
    main()