from statistics import mean
from math import isfinite


def get_selling_recommendation(price_history):
    """
    Analyse historical market prices and generate
    a transparent, data-based selling recommendation.
    """

    if not price_history:
        return {
            "status": "insufficient_data",
            "trend": "Unknown",
            "recommendation": "Market price data is not available yet.",
            "reason": "No historical price observations were found.",
            "observations_available": 0
        }

    try:
        records = sorted(
            price_history,
            key=lambda item: (
                item.get("arrival_date")
                or item.get("observed_at")
                or item.get("saved_at")
                or ""
            )
        )

        prices = []

        for item in records:
            price = float(item["price_per_quintal"])

            if not isfinite(price) or price <= 0:
                continue

            prices.append(price)

        observation_count = len(prices)

        if observation_count == 0:
            return {
                "status": "insufficient_data",
                "trend": "Unknown",
                "recommendation": "No valid market prices are available.",
                "reason": "All available price records were invalid.",
                "observations_available": 0
            }

        latest_price = prices[-1]

        if observation_count == 1:
            return {
                "status": "success",
                "trend": "Not enough historical data",
                "latest_average": round(latest_price, 2),
                "observations_available": 1,
                "confidence": "Low",
                "recommendation": (
                    "A current market price is available. "
                    "Compare offers from different markets before selling."
                ),
                "reason": (
                    "Only one valid price observation is available. "
                    "Price movement cannot yet be established."
                ),
                "disclaimer": (
                    "This is a current market snapshot, "
                    "not a future price prediction."
                )
            }

        midpoint = observation_count // 2

        previous_prices = prices[:midpoint]
        recent_prices = prices[midpoint:]

        previous_average = mean(previous_prices)
        recent_average = mean(recent_prices)

        change = (
            (recent_average - previous_average)
            / previous_average
        ) * 100

        if change >= 3:
            trend = "Rising"
            recommendation = (
                "Market prices are showing an upward trend. "
                "Compare current buyer offers and net returns "
                "before deciding when to sell."
            )

        elif change <= -3:
            trend = "Falling"
            recommendation = (
                "Market prices are showing a downward trend. "
                "Compare available buyer offers and storage "
                "costs before deciding whether to wait."
            )

        else:
            trend = "Stable"
            recommendation = (
                "Market prices are relatively stable. "
                "Compare prices across markets and choose "
                "the offer with the best net return."
            )

        if observation_count >= 6:
            confidence = "Higher"
        elif observation_count >= 4:
            confidence = "Medium"
        else:
            confidence = "Low"

        reason = (
            f"Based on all {observation_count} available price "
            f"observations. The earlier period contains "
            f"{len(previous_prices)} observations and the recent "
            f"period contains {len(recent_prices)} observations."
        )

        return {
            "status": "success",
            "trend": trend,
            "previous_average": round(previous_average, 2),
            "recent_average": round(recent_average, 2),
            "latest_average": round(latest_price, 2),
            "price_change_percent": round(change, 2),
            "observations_available": observation_count,
            "confidence": confidence,
            "recommendation": recommendation,
            "reason": reason,
            "disclaimer": (
                "This is historical price trend analysis, "
                "not a guarantee of future market prices. "
                "Consider current market offers, transport "
                "and storage costs."
            )
        }

    except (KeyError, TypeError, ValueError) as error:
        return {
            "status": "error",
            "message": str(error),
            "trend": "Unknown"
        }