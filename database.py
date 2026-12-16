import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE_FOLDER = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.path.join(DATABASE_FOLDER, "farmsmart.db")


def add_missing_columns(connection, table_name, columns):
    existing_columns = {
        row[1]
        for row in connection.execute(
            f"PRAGMA table_info({table_name})"
        ).fetchall()
    }

    for column_name, column_definition in columns.items():
        if column_name not in existing_columns:
            connection.execute(
                f"ALTER TABLE {table_name} "
                f"ADD COLUMN {column_name} {column_definition}"
            )


def init_db():
    os.makedirs(DATABASE_FOLDER, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        # FARMERS
        connection.execute("""
            CREATE TABLE IF NOT EXISTS farmers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                preferred_language TEXT DEFAULT 'English',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # CROP LISTINGS
        connection.execute("""
            CREATE TABLE IF NOT EXISTS crop_listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                crop_name TEXT NOT NULL,
                quantity_kg REAL NOT NULL,
                quality TEXT,
                location TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farmer_id) REFERENCES farmers(id)
            )
        """)

        # CURRENT MARKET PRICES
        connection.execute("""
            CREATE TABLE IF NOT EXISTS market_prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                crop_name TEXT NOT NULL,
                market_name TEXT NOT NULL,
                location TEXT NOT NULL,
                state TEXT,
                district TEXT,
                variety TEXT,
                grade TEXT,
                price_per_quintal REAL NOT NULL,
                min_price REAL,
                max_price REAL,
                arrival_date TEXT,
                source TEXT,
                data_source_url TEXT,
                observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_demo INTEGER NOT NULL DEFAULT 1,
                is_verified INTEGER NOT NULL DEFAULT 0
            )
        """)

        add_missing_columns(
            connection,
            "market_prices",
            {
                "state": "TEXT",
                "district": "TEXT",
                "variety": "TEXT",
                "grade": "TEXT",
                "min_price": "REAL",
                "max_price": "REAL",
                "arrival_date": "TEXT",
                "data_source_url": "TEXT",
                "is_demo": "INTEGER NOT NULL DEFAULT 1",
                "is_verified": "INTEGER NOT NULL DEFAULT 0"
            }
        )

        # PERMANENT DAILY MARKET PRICE HISTORY
        connection.execute("""
            CREATE TABLE IF NOT EXISTS market_price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                crop_name TEXT NOT NULL,
                market_name TEXT NOT NULL,
                location TEXT,
                state TEXT,
                district TEXT,
                variety TEXT,
                grade TEXT,
                price_per_quintal REAL NOT NULL,
                min_price REAL,
                max_price REAL,
                arrival_date TEXT NOT NULL,
                source TEXT NOT NULL,
                data_source_url TEXT,
                saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                UNIQUE (
                    crop_name,
                    market_name,
                    state,
                    variety,
                    grade,
                    arrival_date,
                    source
                )
            )
        """)

        # FARM PROFILES
        connection.execute("""
            CREATE TABLE IF NOT EXISTS farm_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                farm_name TEXT,
                location TEXT NOT NULL,
                crop_name TEXT NOT NULL,
                land_size REAL NOT NULL,
                land_unit TEXT DEFAULT 'Acre',
                sowing_date TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farmer_id)
                    REFERENCES farmers(id) ON DELETE CASCADE
            )
        """)

        # FARM ACTIVITY PLANNER
        connection.execute("""
            CREATE TABLE IF NOT EXISTS farm_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                farm_id INTEGER,
                task_name TEXT NOT NULL,
                task_date TEXT NOT NULL,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farmer_id)
                    REFERENCES farmers(id) ON DELETE CASCADE,
                FOREIGN KEY (farm_id)
                    REFERENCES farm_profiles(id) ON DELETE SET NULL
            )
        """)

        # FARM EXPENSES
        connection.execute("""
            CREATE TABLE IF NOT EXISTS farm_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                farm_id INTEGER,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                expense_date TEXT NOT NULL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farmer_id)
                    REFERENCES farmers(id) ON DELETE CASCADE,
                FOREIGN KEY (farm_id)
                    REFERENCES farm_profiles(id) ON DELETE SET NULL
            )
        """)

        # IRRIGATION RECORDS
        connection.execute("""
            CREATE TABLE IF NOT EXISTS irrigation_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                farm_id INTEGER,
                crop_name TEXT NOT NULL,
                irrigation_date TEXT NOT NULL,
                water_amount REAL,
                water_unit TEXT DEFAULT 'Litres',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farmer_id)
                    REFERENCES farmers(id) ON DELETE CASCADE,
                FOREIGN KEY (farm_id)
                    REFERENCES farm_profiles(id) ON DELETE SET NULL
            )
        """)

        # BUYER LISTINGS
        # Listings are not treated as verified unless approved.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS buyer_listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                buyer_name TEXT NOT NULL,
                crop_name TEXT NOT NULL,
                min_quantity_kg REAL NOT NULL,
                max_quantity_kg REAL NOT NULL,
                location TEXT NOT NULL,
                contact_details TEXT,
                is_verified INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # INDEXES
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_market_crop_date
            ON market_prices(crop_name, arrival_date)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_market_location
            ON market_prices(state, district, market_name)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_history_crop_date
            ON market_price_history(crop_name, arrival_date)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_history_market
            ON market_price_history(market_name, state)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_farms_farmer
            ON farm_profiles(farmer_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_tasks_farmer_date
            ON farm_tasks(farmer_id, task_date)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_expenses_farmer_date
            ON farm_expenses(farmer_id, expense_date)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_irrigation_farmer_date
            ON irrigation_records(farmer_id, irrigation_date)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_buyers_crop_location
            ON buyer_listings(crop_name, location)
        """)

        connection.commit()

        print("FarmSmart AI database initialized successfully!")
        print("Market history and farm management tables are ready!")
        print("Buyer listings table is ready!")

    finally:
        connection.close()


if __name__ == "__main__":
    init_db()