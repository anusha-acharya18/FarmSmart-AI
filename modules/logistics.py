def calculate_logistics_cost(
    quantity_kg,
    distance_km,
    transport_rate_per_km,
    storage_cost_per_kg
):
    """
    Calculate estimated transportation and storage costs.
    All costs are in Indian Rupees.
    """

    try:
        quantity_kg = float(quantity_kg)
        distance_km = float(distance_km)
        transport_rate_per_km = float(transport_rate_per_km)
        storage_cost_per_kg = float(storage_cost_per_kg)

        if quantity_kg <= 0:
            raise ValueError("Quantity must be greater than zero.")

        if distance_km < 0:
            raise ValueError("Distance cannot be negative.")

        if transport_rate_per_km < 0 or storage_cost_per_kg < 0:
            raise ValueError("Rates cannot be negative.")

        transport_cost = distance_km * transport_rate_per_km
        storage_cost = quantity_kg * storage_cost_per_kg
        total_cost = transport_cost + storage_cost

        return {
            "status": "success",
            "quantity_kg": quantity_kg,
            "distance_km": distance_km,
            "transport_cost": round(transport_cost, 2),
            "storage_cost": round(storage_cost, 2),
            "total_logistics_cost": round(total_cost, 2)
        }

    except (ValueError, TypeError) as error:
        return {
            "status": "error",
            "message": str(error)
        }