from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

import sqlite3
import os
import traceback

from database import init_db, DATABASE_PATH

from modules.market_analysis import get_market_comparison
from modules.profit_calculator import calculate_net_profit
from modules.recommendation import get_selling_recommendation
from modules.logistics import calculate_logistics_cost

from modules.price_prediction import (
    compare_future_forecasts,
    compare_prediction_models
)

from modules.voice_assistant import (
    get_supported_languages,
    process_voice_text,
    prepare_voice_response
)

from modules.weather import weather_bp
from modules.translator import translator_bp
from modules.disease import disease_bp


# ==========================================
# FLASK APPLICATION CONFIGURATION
# ==========================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "farmsmart-ai-development-secret-key"
)

app.register_blueprint(weather_bp)
app.register_blueprint(translator_bp)
app.register_blueprint(disease_bp)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


# ==========================================
# LOGIN VALIDATION
# ==========================================

def login_required():

    return "farmer_id" in session


# ==========================================
# GET FARMER'S OWN CROP
# ==========================================

def get_farmer_crop(crop_id):

    connection = get_db_connection()

    try:

        crop = connection.execute(
            """
            SELECT *
            FROM crop_listings
            WHERE id = ?
              AND farmer_id = ?
            """,
            (
                crop_id,
                session["farmer_id"]
            )
        ).fetchone()

        return crop

    finally:
        connection.close()


# ==========================================
# REQUEST AND RESPONSE LOGGING
# ==========================================

@app.before_request
def track_requests():

    print(
        f"\n[REQUEST] {request.method} {request.path}",
        flush=True
    )


@app.after_request
def track_responses(response):

    print(
        f"[RESPONSE] {request.method} "
        f"{request.path} Status: {response.status_code}",
        flush=True
    )

    return response


# ==========================================
# ERROR HANDLING
# ==========================================

@app.errorhandler(404)
def page_not_found(error):

    if request.path.startswith("/api/"):

        return jsonify({
            "status": "error",
            "message": "API endpoint not found.",
            "requested_path": request.path
        }), 404

    return error


@app.errorhandler(500)
def internal_server_error(error):

    traceback.print_exc()

    if request.path.startswith("/api/"):

        return jsonify({
            "status": "error",
            "message": "Internal server error."
        }), 500

    return error


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    if login_required():

        return redirect(
            url_for("dashboard")
        )

    return render_template("index.html")


# ==========================================
# FARMER REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get(
            "full_name", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        if not full_name or not email or not password:

            flash(
                "Please fill in all required fields.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        password_hash = generate_password_hash(
            password
        )

        connection = get_db_connection()

        try:

            connection.execute(
                """
                INSERT INTO farmers (
                    full_name,
                    email,
                    password_hash
                )
                VALUES (?, ?, ?)
                """,
                (
                    full_name,
                    email,
                    password_hash
                )
            )

            connection.commit()

            flash(
                "Registration successful. Please log in.",
                "success"
            )

            return redirect(
                url_for("login")
            )

        except sqlite3.IntegrityError:

            flash(
                "This email address is already registered.",
                "error"
            )

        finally:
            connection.close()

    return render_template("register.html")


# ==========================================
# FARMER LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        connection = get_db_connection()

        try:

            farmer = connection.execute(
                """
                SELECT *
                FROM farmers
                WHERE email = ?
                """,
                (email,)
            ).fetchone()

        finally:
            connection.close()

        if (
            farmer
            and check_password_hash(
                farmer["password_hash"],
                password
            )
        ):

            session.clear()

            session["farmer_id"] = farmer["id"]
            session["farmer_name"] = farmer["full_name"]

            flash(
                "Login successful!",
                "success"
            )

            return redirect(
                url_for("dashboard")
            )

        flash(
            "Invalid email or password.",
            "error"
        )

    return render_template("login.html")


# ==========================================
# FARMER DASHBOARD
# ==========================================

@app.route("/dashboard")
def dashboard():

    if not login_required():

        return redirect(
            url_for("login")
        )

    connection = get_db_connection()

    try:

        crops = connection.execute(
            """
            SELECT *
            FROM crop_listings
            WHERE farmer_id = ?
            ORDER BY created_at DESC
            """,
            (session["farmer_id"],)
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "dashboard.html",
        farmer_name=session.get("farmer_name"),
        crops=crops
    )


# ==========================================
# ADD CROP INFORMATION
# ==========================================

@app.route("/add_crop", methods=["POST"])
def add_crop():

    if not login_required():

        return redirect(
            url_for("login")
        )

    crop_name = request.form.get(
        "crop_name", ""
    ).strip()

    quantity = request.form.get(
        "quantity_kg", ""
    ).strip()

    quality = request.form.get(
        "quality", ""
    ).strip()

    location = request.form.get(
        "location", ""
    ).strip()

    if not crop_name or not quantity or not location:

        flash(
            "Please enter all required crop information.",
            "error"
        )

        return redirect(
            url_for("dashboard")
        )

    try:

        quantity_kg = float(quantity)

        if quantity_kg <= 0:
            raise ValueError

    except ValueError:

        flash(
            "Please enter a valid crop quantity.",
            "error"
        )

        return redirect(
            url_for("dashboard")
        )

    connection = get_db_connection()

    try:

        connection.execute(
            """
            INSERT INTO crop_listings (
                farmer_id,
                crop_name,
                quantity_kg,
                quality,
                location
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session["farmer_id"],
                crop_name,
                quantity_kg,
                quality,
                location
            )
        )

        connection.commit()

        flash(
            "Crop information saved successfully!",
            "success"
        )

    except Exception:

        traceback.print_exc()

        flash(
            "Unable to save crop information.",
            "error"
        )

    finally:
        connection.close()

    return redirect(
        url_for("dashboard")
    )


# ==========================================
# MARKET PRICE COMPARISON
# ==========================================

@app.route("/market_comparison/<int:crop_id>")
def market_comparison(crop_id):

    if not login_required():

        return redirect(
            url_for("login")
        )

    crop = get_farmer_crop(crop_id)

    if crop is None:

        flash(
            "Crop not found.",
            "error"
        )

        return redirect(
            url_for("dashboard")
        )

    try:

        comparison = get_market_comparison(
            crop["crop_name"]
        )

        return render_template(
            "market_comparison.html",
            crop=crop,
            comparison=comparison
        )

    except Exception:

        traceback.print_exc()

        flash(
            "Unable to load market price comparison.",
            "error"
        )

        return redirect(
            url_for("dashboard")
        )
    # ==========================================
# LOGISTICS CALCULATOR
# ==========================================

@app.route("/calculate_logistics", methods=["POST"])
def calculate_logistics():

    if not login_required():
        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    try:
        data = request.get_json(silent=True) or request.form

        quantity = float(data.get("quantity_kg", 0))
        distance = float(data.get("distance_km", 0))

        transport_rate = float(
            data.get("transport_rate_per_km", 0)
        )

        storage_rate = float(
            data.get(
                "storage_rate_per_kg",
                data.get("storage_cost_per_kg", 0)
            )
        )

        result = calculate_logistics_cost(
            quantity,
            distance,
            transport_rate,
            storage_rate
        )

        return jsonify(result)

    except (TypeError, ValueError):
        return jsonify({
            "status": "error",
            "message": "Please enter valid logistics values."
        }), 400

    except Exception:
        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to calculate logistics costs."
        }), 500


# ==========================================
# AI SELLING RECOMMENDATION
# ==========================================

@app.route(
    "/api/selling_recommendations/<int:crop_id>",
    endpoint="api_selling_recommendation"
)
@app.route("/api/selling_recommendation/<int:crop_id>")
def api_selling_recommendations(crop_id):

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    crop = get_farmer_crop(crop_id)

    if crop is None:

        return jsonify({
            "status": "error",
            "message": "Crop not found."
        }), 404

    connection = get_db_connection()

    try:

        price_history = connection.execute(
            """
            SELECT *
            FROM market_price_history
            WHERE LOWER(TRIM(crop_name)) = LOWER(TRIM(?))
            ORDER BY arrival_date ASC
            """,
            (crop["crop_name"],)
        ).fetchall()

    finally:
        connection.close()

    try:

        recommendation_data = get_selling_recommendation(
            [dict(row) for row in price_history]
        )

        return jsonify({
            "crop_name": crop["crop_name"],
            "observation_count": len(price_history),
            **recommendation_data
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to generate selling recommendation."
        }), 500


# ==========================================
# AI FUTURE CROP PRICE PREDICTION
# ==========================================

@app.route("/api/price_prediction/<int:crop_id>")
def api_price_prediction(crop_id):

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    crop = get_farmer_crop(crop_id)

    if crop is None:

        return jsonify({
            "status": "error",
            "message": "Crop not found."
        }), 404

    try:

        crop_name = crop["crop_name"]

        forecasts = compare_future_forecasts(
            crop_name=crop_name,
            forecast_days=7
        )

        backtesting = compare_prediction_models(
            crop_name=crop_name,
            forecast_days=7
        )

        return jsonify({
            "status": forecasts.get("status", "error"),
            "crop_name": crop_name,
            "observation_count": forecasts.get(
                "observations_available", 0
            ),
            "forecast": forecasts,
            "backtesting": backtesting
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Future price prediction is not available."
        }), 500


# ==========================================
# BACKWARD-COMPATIBLE SELLING RECOMMENDATION
# ==========================================

@app.route("/selling_recommendation", methods=["POST"])
def selling_recommendation():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    try:

        data = request.get_json(silent=True) or {}

        crop_id = data.get("crop_id")

        if not crop_id:

            return jsonify({
                "status": "error",
                "message": "Crop ID is required."
            }), 400

        crop = get_farmer_crop(int(crop_id))

        if crop is None:

            return jsonify({
                "status": "error",
                "message": "Crop not found."
            }), 404

        connection = get_db_connection()

        try:

            history = connection.execute(
                """
                SELECT *
                FROM market_price_history
                WHERE LOWER(TRIM(crop_name)) = LOWER(TRIM(?))
                ORDER BY arrival_date ASC
                """,
                (crop["crop_name"],)
            ).fetchall()

        finally:
            connection.close()

        result = get_selling_recommendation(
            [dict(row) for row in history]
        )

        return jsonify({
            "crop_name": crop["crop_name"],
            "observation_count": len(history),
            **result
        })

    except (TypeError, ValueError):

        return jsonify({
            "status": "error",
            "message": "Invalid crop ID."
        }), 400

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to generate recommendation."
        }), 500


# ==========================================
# VOICE ASSISTANT - SUPPORTED LANGUAGES
# ==========================================

@app.route("/voice/languages")
def voice_languages():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    try:

        languages = get_supported_languages()

        return jsonify({
            "status": "success",
            "languages": languages
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to load supported languages."
        }), 500


# ==========================================
# VOICE ASSISTANT - PROCESS SPEECH TEXT
# ==========================================

@app.route("/voice/process", methods=["POST"])
def voice_process():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "").strip()
        language = data.get("language", "English")

        if not text:

            return jsonify({
                "status": "error",
                "message": "Please speak or enter a message."
            }), 400

        result = process_voice_text(
            text,
            language
        )

        return jsonify(result)

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to process voice input."
        }), 500


# ==========================================
# VOICE ASSISTANT - PREPARE RESPONSE
# ==========================================

@app.route("/voice/respond", methods=["POST"])
def voice_respond():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "").strip()
        language = data.get("language", "English")

        if not text:

            return jsonify({
                "status": "error",
                "message": "Response text is required."
            }), 400

        result = prepare_voice_response(
            text,
            language
        )

        return jsonify(result)

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to prepare voice response."
        }), 500
    # ==========================================
# FARM MANAGEMENT - FARM PROFILES
# ==========================================

@app.route("/api/farms", methods=["GET", "POST"])
def manage_farms():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    connection = get_db_connection()

    try:

        if request.method == "POST":

            data = request.get_json(silent=True) or {}

            farm_name = data.get("farm_name", "").strip()
            location = data.get("location", "").strip()
            crop_name = data.get("crop_name", "").strip()

            try:
                land_size = float(data.get("land_size", 0))
            except (TypeError, ValueError):
                land_size = 0

            land_unit = data.get("land_unit", "Acre")
            sowing_date = data.get("sowing_date")

            if (
                not location
                or not crop_name
                or land_size <= 0
            ):

                return jsonify({
                    "status": "error",
                    "message": "Please provide valid farm details."
                }), 400

            cursor = connection.execute(
                """
                INSERT INTO farm_profiles (
                    farmer_id,
                    farm_name,
                    location,
                    crop_name,
                    land_size,
                    land_unit,
                    sowing_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session["farmer_id"],
                    farm_name,
                    location,
                    crop_name,
                    land_size,
                    land_unit,
                    sowing_date
                )
            )

            connection.commit()

            return jsonify({
                "status": "success",
                "message": "Farm profile created successfully.",
                "farm_id": cursor.lastrowid
            }), 201

        farms = connection.execute(
            """
            SELECT *
            FROM farm_profiles
            WHERE farmer_id = ?
            ORDER BY created_at DESC
            """,
            (session["farmer_id"],)
        ).fetchall()

        return jsonify({
            "status": "success",
            "farms": [dict(farm) for farm in farms]
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to manage farm profiles."
        }), 500

    finally:
        connection.close()


# ==========================================
# FARM MANAGEMENT - TASK PLANNER
# ==========================================

@app.route("/api/farm-tasks", methods=["GET", "POST"])
def manage_farm_tasks():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    connection = get_db_connection()

    try:

        if request.method == "POST":

            data = request.get_json(silent=True) or {}

            task_name = data.get("task_name", "").strip()
            task_date = data.get("task_date", "").strip()
            notes = data.get("notes", "").strip()
            farm_id = data.get("farm_id")

            if not task_name or not task_date:

                return jsonify({
                    "status": "error",
                    "message": "Task name and date are required."
                }), 400

            if farm_id:

                farm = connection.execute(
                    """
                    SELECT id
                    FROM farm_profiles
                    WHERE id = ?
                      AND farmer_id = ?
                    """,
                    (
                        farm_id,
                        session["farmer_id"]
                    )
                ).fetchone()

                if farm is None:

                    return jsonify({
                        "status": "error",
                        "message": "Farm not found."
                    }), 404

            cursor = connection.execute(
                """
                INSERT INTO farm_tasks (
                    farmer_id,
                    farm_id,
                    task_name,
                    task_date,
                    notes
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session["farmer_id"],
                    farm_id,
                    task_name,
                    task_date,
                    notes
                )
            )

            connection.commit()

            return jsonify({
                "status": "success",
                "message": "Farm task created successfully.",
                "task_id": cursor.lastrowid
            }), 201

        tasks = connection.execute(
            """
            SELECT t.*, f.farm_name
            FROM farm_tasks t
            LEFT JOIN farm_profiles f
              ON t.farm_id = f.id
             AND f.farmer_id = t.farmer_id
            WHERE t.farmer_id = ?
            ORDER BY t.task_date ASC
            """,
            (session["farmer_id"],)
        ).fetchall()

        return jsonify({
            "status": "success",
            "tasks": [dict(task) for task in tasks]
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to manage farm tasks."
        }), 500

    finally:
        connection.close()


# ==========================================
# FARM MANAGEMENT - COMPLETE TASK
# ==========================================

@app.route(
    "/api/farm-tasks/<int:task_id>/complete",
    methods=["POST"]
)
def complete_farm_task(task_id):

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    connection = get_db_connection()

    try:

        cursor = connection.execute(
            """
            UPDATE farm_tasks
            SET status = 'Completed'
            WHERE id = ?
              AND farmer_id = ?
            """,
            (
                task_id,
                session["farmer_id"]
            )
        )

        connection.commit()

        if cursor.rowcount == 0:

            return jsonify({
                "status": "error",
                "message": "Task not found."
            }), 404

        return jsonify({
            "status": "success",
            "message": "Farm task marked as completed."
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to update farm task."
        }), 500

    finally:
        connection.close()


# ==========================================
# FARM MANAGEMENT - EXPENSES
# ==========================================

@app.route("/api/farm-expenses", methods=["GET", "POST"])
def manage_farm_expenses():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    connection = get_db_connection()

    try:

        if request.method == "POST":

            data = request.get_json(silent=True) or {}

            category = data.get("category", "").strip()
            expense_date = data.get("expense_date", "").strip()
            notes = data.get("notes", "").strip()
            farm_id = data.get("farm_id")

            try:
                amount = float(data.get("amount", 0))
            except (TypeError, ValueError):
                amount = 0

            if not category or not expense_date or amount <= 0:

                return jsonify({
                    "status": "error",
                    "message": "Please enter valid expense details."
                }), 400

            if farm_id:

                farm = connection.execute(
                    """
                    SELECT id
                    FROM farm_profiles
                    WHERE id = ?
                      AND farmer_id = ?
                    """,
                    (
                        farm_id,
                        session["farmer_id"]
                    )
                ).fetchone()

                if farm is None:

                    return jsonify({
                        "status": "error",
                        "message": "Farm not found."
                    }), 404

            cursor = connection.execute(
                """
                INSERT INTO farm_expenses (
                    farmer_id,
                    farm_id,
                    category,
                    amount,
                    expense_date,
                    notes
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session["farmer_id"],
                    farm_id,
                    category,
                    amount,
                    expense_date,
                    notes
                )
            )

            connection.commit()

            return jsonify({
                "status": "success",
                "message": "Expense recorded successfully.",
                "expense_id": cursor.lastrowid
            }), 201

        expenses = connection.execute(
            """
            SELECT e.*, f.farm_name
            FROM farm_expenses e
            LEFT JOIN farm_profiles f
              ON e.farm_id = f.id
             AND f.farmer_id = e.farmer_id
            WHERE e.farmer_id = ?
            ORDER BY e.expense_date DESC
            """,
            (session["farmer_id"],)
        ).fetchall()

        return jsonify({
            "status": "success",
            "expenses": [
                dict(expense)
                for expense in expenses
            ]
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to manage farm expenses."
        }), 500

    finally:
        connection.close()


# ==========================================
# FARM MANAGEMENT - IRRIGATION
# ==========================================

@app.route("/api/irrigation", methods=["GET", "POST"])
def manage_irrigation():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    connection = get_db_connection()

    try:

        if request.method == "POST":

            data = request.get_json(silent=True) or {}

            crop_name = data.get("crop_name", "").strip()
            irrigation_date = data.get(
                "irrigation_date", ""
            ).strip()

            water_unit = data.get("water_unit", "Litres")
            notes = data.get("notes", "").strip()
            farm_id = data.get("farm_id")

            water_amount = data.get("water_amount")

            if not crop_name or not irrigation_date:

                return jsonify({
                    "status": "error",
                    "message": "Crop name and irrigation date are required."
                }), 400

            if water_amount is not None:

                try:
                    water_amount = float(water_amount)

                    if water_amount < 0:
                        raise ValueError

                except (TypeError, ValueError):

                    return jsonify({
                        "status": "error",
                        "message": "Enter a valid water amount."
                    }), 400

            if farm_id:

                farm = connection.execute(
                    """
                    SELECT id
                    FROM farm_profiles
                    WHERE id = ?
                      AND farmer_id = ?
                    """,
                    (
                        farm_id,
                        session["farmer_id"]
                    )
                ).fetchone()

                if farm is None:

                    return jsonify({
                        "status": "error",
                        "message": "Farm not found."
                    }), 404

            cursor = connection.execute(
                """
                INSERT INTO irrigation_records (
                    farmer_id,
                    farm_id,
                    crop_name,
                    irrigation_date,
                    water_amount,
                    water_unit,
                    notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session["farmer_id"],
                    farm_id,
                    crop_name,
                    irrigation_date,
                    water_amount,
                    water_unit,
                    notes
                )
            )

            connection.commit()

            return jsonify({
                "status": "success",
                "message": "Irrigation record saved successfully.",
                "irrigation_id": cursor.lastrowid
            }), 201

        records = connection.execute(
            """
            SELECT *
            FROM irrigation_records
            WHERE farmer_id = ?
            ORDER BY irrigation_date DESC
            """,
            (session["farmer_id"],)
        ).fetchall()

        return jsonify({
            "status": "success",
            "records": [
                dict(record)
                for record in records
            ]
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to manage irrigation records."
        }), 500

    finally:
        connection.close()


# ==========================================
# FARM MANAGEMENT - SUMMARY
# ==========================================

@app.route("/api/farm-summary")
def farm_summary():

    if not login_required():

        return jsonify({
            "status": "error",
            "message": "Login required."
        }), 401

    connection = get_db_connection()

    try:

        farmer_id = session["farmer_id"]

        farm_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM farm_profiles
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        ).fetchone()[0]

        task_summary = connection.execute(
            """
            SELECT
                COUNT(*) AS total_tasks,
                SUM(
                    CASE
                        WHEN status = 'Completed' THEN 1
                        ELSE 0
                    END
                ) AS completed_tasks
            FROM farm_tasks
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        ).fetchone()

        expense_summary = connection.execute(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM farm_expenses
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        ).fetchone()[0]

        irrigation_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM irrigation_records
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        ).fetchone()[0]

        return jsonify({
            "status": "success",
            "farm_count": farm_count,
            "total_tasks": task_summary["total_tasks"] or 0,
            "completed_tasks": (
                task_summary["completed_tasks"] or 0
            ),
            "total_expenses": expense_summary,
            "irrigation_records": irrigation_count
        })

    except Exception:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "message": "Unable to load farm summary."
        }), 500

    finally:
        connection.close()


# ==========================================
# FARMER LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    flash(
        "You have been logged out successfully.",
        "success"
    )

    return redirect(
        url_for("login")
    )


# ==========================================
# APPLICATION STARTUP
# ==========================================

if __name__ == "__main__":

    init_db()

    print("\n====================================")
    print("🌾 FARMSMART AI")
    print("====================================")

    print("\nDatabase:")
    print(DATABASE_PATH)

    print("\nRegistered Routes:")

    for route in app.url_map.iter_rules():
        print(
            f"{route.endpoint:35} {route}"
        )

    print("\nStarting Flask application...")
    print("Open: http://127.0.0.1:5000")

    app.run(
        debug=True,
        use_reloader=False,
        host="127.0.0.1",
        port=5000
    )