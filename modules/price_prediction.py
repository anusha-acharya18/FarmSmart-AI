import sqlite3
from pathlib import Path
from statistics import mean
from math import sqrt, isfinite


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "farmsmart.db"


def get_daily_prices(crop_name="Tomato"):

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        rows = connection.execute(
            """
            SELECT
                arrival_date,
                AVG(price_per_quintal),
                COUNT(*)
            FROM market_price_history
            WHERE LOWER(TRIM(crop_name)) = LOWER(TRIM(?))
              AND price_per_quintal > 0
              AND arrival_date IS NOT NULL
              AND TRIM(arrival_date) != ''
              AND NOT (
                  market_name = 'Patti APMC'
                  AND state = 'Punjab'
                  AND source = 'AGMARKNET'
                  AND ABS(price_per_quintal - 0.01) < 0.000001
                  AND min_price IS NULL
                  AND max_price IS NULL
                  AND (variety IS NULL OR TRIM(variety) = '')
              )
            GROUP BY arrival_date
            ORDER BY arrival_date ASC
            """,
            (crop_name,)
        ).fetchall()

        return [
            {
                "date": row[0],
                "average_price": float(row[1]),
                "market_count": row[2]
            }
            for row in rows
        ]

    finally:
        connection.close()


def forecast_model_1(prices, forecast_days):

    recent_prices = prices[-14:]

    daily_changes = [
        recent_prices[i] - recent_prices[i - 1]
        for i in range(1, len(recent_prices))
    ]

    average_change = mean(daily_changes)
    average_price = mean(recent_prices)

    maximum_change = average_price * 0.05

    average_change = max(
        -maximum_change,
        min(average_change, maximum_change)
    )

    latest_price = recent_prices[-1]

    return [
        max(0, latest_price + average_change * day)
        for day in range(1, forecast_days + 1)
    ]


def forecast_model_2(prices, forecast_days):

    average_price = mean(prices[-7:])

    return [
        average_price
        for _ in range(forecast_days)
    ]


def forecast_model_3(prices, forecast_days):

    recent_prices = prices[-14:]

    x_values = list(range(len(recent_prices)))

    x_mean = mean(x_values)
    y_mean = mean(recent_prices)

    numerator = sum(
        (x - x_mean) * (y - y_mean)
        for x, y in zip(x_values, recent_prices)
    )

    denominator = sum(
        (x - x_mean) ** 2
        for x in x_values
    )

    if denominator == 0:
        return [y_mean for _ in range(forecast_days)]

    slope = numerator / denominator
    intercept = y_mean - slope * x_mean

    predictions = []

    for day in range(1, forecast_days + 1):

        future_x = len(recent_prices) - 1 + day

        predicted_price = intercept + slope * future_x

        predictions.append(max(0, predicted_price))

    return predictions


def validate_forecast_input(crop_name, forecast_days):

    if not isinstance(crop_name, str) or not crop_name.strip():
        return "A valid crop name is required."

    if (
        not isinstance(forecast_days, int)
        or not 1 <= forecast_days <= 14
    ):
        return "Forecast days must be between 1 and 14."

    return None


def compare_future_forecasts(crop_name="Tomato", forecast_days=7):

    validation_error = validate_forecast_input(
        crop_name,
        forecast_days
    )

    if validation_error:
        return {
            "status": "error",
            "message": validation_error
        }

    history = get_daily_prices(crop_name)

    if len(history) < 14:
        return {
            "status": "insufficient_data",
            "message": (
                "At least 14 daily observations are required."
            ),
            "observations_available": len(history)
        }

    prices = [
        item["average_price"]
        for item in history
    ]

    if not all(isfinite(price) and price > 0 for price in prices):
        return {
            "status": "error",
            "message": "Invalid historical market prices found."
        }

    models = {
        "14-day price-change model": forecast_model_1,
        "7-day moving-average model": forecast_model_2,
        "14-day linear-regression model": forecast_model_3
    }

    all_predictions = {
        name: function(prices, forecast_days)
        for name, function in models.items()
    }

    forecast_comparison = []

    for day in range(forecast_days):

        forecast_comparison.append({
            "day": day + 1,
            "original_model": round(
                all_predictions[
                    "14-day price-change model"
                ][day], 2
            ),
            "moving_average_model": round(
                all_predictions[
                    "7-day moving-average model"
                ][day], 2
            ),
            "linear_regression_model": round(
                all_predictions[
                    "14-day linear-regression model"
                ][day], 2
            )
        })

    return {
        "status": "success",
        "crop_name": crop_name,
        "latest_market_price": round(prices[-1], 2),
        "forecast_days": forecast_days,
        "observations_available": len(history),
        "forecast_comparison": forecast_comparison,
        "data_filter": (
            "Confirmed Patti APMC placeholder records excluded."
        ),
        "disclaimer": (
            "All forecasts are experimental statistical estimates "
            "based on historical market prices. They are not guaranteed "
            "future prices or trained machine-learning predictions."
        )
    }


def compare_prediction_models(crop_name="Tomato", forecast_days=7):

    validation_error = validate_forecast_input(
        crop_name,
        forecast_days
    )

    if validation_error:
        return {
            "status": "error",
            "message": validation_error
        }

    history = get_daily_prices(crop_name)

    minimum_data = 14 + forecast_days

    if len(history) < minimum_data:
        return {
            "status": "insufficient_data",
            "message": (
                f"At least {minimum_data} daily observations "
                "are required for backtesting."
            ),
            "observations_available": len(history)
        }

    prices = [
        item["average_price"]
        for item in history
    ]

    models = {
        "14-day price-change model": forecast_model_1,
        "7-day moving-average model": forecast_model_2,
        "14-day linear-regression model": forecast_model_3
    }

    results = {}

    for model_name, forecast_function in models.items():

        errors = []
        squared_errors = []
        percentage_errors = []

        for origin in range(
            14,
            len(history) - forecast_days + 1
        ):

            training_prices = prices[origin - 14:origin]

            actual_prices = prices[
                origin:origin + forecast_days
            ]

            predictions = forecast_function(
                training_prices,
                forecast_days
            )

            for predicted, actual in zip(
                predictions,
                actual_prices
            ):

                error = abs(predicted - actual)

                errors.append(error)
                squared_errors.append(
                    (predicted - actual) ** 2
                )

                percentage_errors.append(
                    error / actual * 100
                )

        if not errors:
            continue

        results[model_name] = {
            "MAE": round(mean(errors), 2),
            "RMSE": round(sqrt(mean(squared_errors)), 2),
            "MAPE_percent": round(mean(percentage_errors), 2),
            "comparisons": len(errors)
        }

    if not results:
        return {
            "status": "insufficient_data",
            "message": "Not enough data for model backtesting."
        }

    best_model = min(
        results,
        key=lambda name: results[name]["MAE"]
    )

    return {
        "status": "success",
        "historical_observations": len(history),
        "forecast_days": forecast_days,
        "backtesting_windows": (
            len(history) - 14 - forecast_days + 1
        ),
        "model_results": results,
        "best_model_by_MAE": best_model,
        "disclaimer": (
            "Historical backtesting does not guarantee future "
            "prediction accuracy. Test windows overlap."
        )
    }


if __name__ == "__main__":

    print("\n================================")
    print("FARMSMART AI - THREE MODEL FORECAST")
    print("================================")

    forecasts = compare_future_forecasts(
        crop_name="Tomato",
        forecast_days=7
    )

    for key, value in forecasts.items():
        print(f"{key}: {value}")

    print("\n================================")
    print("THREE MODEL BACKTESTING RESULTS")
    print("================================")

    backtest = compare_prediction_models(
        crop_name="Tomato",
        forecast_days=7
    )

    for key, value in backtest.items():
        print(f"{key}: {value}")