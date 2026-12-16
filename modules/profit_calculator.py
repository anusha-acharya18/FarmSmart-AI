def calculate_net_profit(
    quantity_kg,
    price_per_quintal,
    transport_cost,
    storage_cost
):
    """
    Calculate crop revenue, expenses and estimated net profit.

    Currency: Indian Rupees (INR)
    1 quintal = 100 kilograms.
    """

    try:
        # Convert inputs into numbers
        quantity_kg = float(quantity_kg)
        price_per_quintal = float(price_per_quintal)
        transport_cost = float(transport_cost)
        storage_cost = float(storage_cost)

        # Validate inputs
        values = {
            "Quantity": quantity_kg,
            "Market price": price_per_quintal,
            "Transport cost": transport_cost,
            "Storage cost": storage_cost
        }

        for field, value in values.items():
            if not (value >= 0 and value < float("inf")):
                raise ValueError(
                    f"{field} must be a valid non-negative number."
                )

        if quantity_kg <= 0:
            raise ValueError(
                "Quantity must be greater than zero."
            )

        # Convert kilograms into quintals
        quantity_quintals = quantity_kg / 100

        # Calculate gross revenue
        gross_revenue = (
            quantity_quintals * price_per_quintal
        )

        # Calculate expenses
        total_expenses = (
            transport_cost + storage_cost
        )

        # Calculate net profit or loss
        net_profit = (
            gross_revenue - total_expenses
        )

        # Calculate profit margin
        if gross_revenue > 0:
            profit_margin = (
                net_profit / gross_revenue
            ) * 100
        else:
            profit_margin = 0

        # Determine financial result
        if net_profit > 0:
            result_type = "Profit"
            message = "Your estimated crop sale is profitable."

        elif net_profit < 0:
            result_type = "Loss"
            message = "Your estimated expenses exceed your revenue."

        else:
            result_type = "Break-even"
            message = "Your revenue equals your total expenses."

        return {
            "status": "success",
            "currency": "INR",
            "quantity_kg": round(quantity_kg, 2),
            "quantity_quintals": round(quantity_quintals, 2),
            "price_per_quintal": round(price_per_quintal, 2),
            "gross_revenue": round(gross_revenue, 2),
            "transport_cost": round(transport_cost, 2),
            "storage_cost": round(storage_cost, 2),
            "total_expenses": round(total_expenses, 2),
            "net_profit": round(net_profit, 2),
            "profit_margin_percentage": round(
                profit_margin, 2
            ),
            "result_type": result_type,
            "message": message
        }

    except (ValueError, TypeError, OverflowError) as error:

        return {
            "status": "error",
            "message": str(error)
        }