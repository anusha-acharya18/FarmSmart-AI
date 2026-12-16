def find_matching_buyers(crop_name, quantity_kg, location, buyers):
    """
    Match a farmer's crop listing with buyer requirements.

    Buyers must come from verified listings or clearly
    labelled test data. This function does not invent buyers.
    """

    if not crop_name or not location:
        return {
            "status": "error",
            "message": "Crop name and location are required.",
            "matches": []
        }

    try:
        quantity_kg = float(quantity_kg)

        if quantity_kg <= 0:
            raise ValueError("Quantity must be greater than zero.")

        matches = []

        for buyer in buyers:
            buyer_crop = str(
                buyer.get("crop_name", "")
            ).strip()

            buyer_location = str(
                buyer.get("location", "")
            ).strip()

            minimum_quantity = float(
                buyer.get("min_quantity_kg", 0)
            )

            maximum_quantity = float(
                buyer.get("max_quantity_kg", float("inf"))
            )

            crop_matches = (
                buyer_crop.lower() == crop_name.strip().lower()
            )

            quantity_matches = (
                minimum_quantity <= quantity_kg <= maximum_quantity
            )

            location_matches = (
                buyer_location.lower() == location.strip().lower()
            )

            if crop_matches and quantity_matches and location_matches:
                matches.append({
                    "buyer_name": buyer.get("buyer_name", "Unnamed buyer"),
                    "crop_name": buyer_crop,
                    "location": buyer_location,
                    "contact": buyer.get("contact", ""),
                    "minimum_quantity_kg": minimum_quantity,
                    "maximum_quantity_kg": maximum_quantity,
                    "source": buyer.get("source", "Unverified listing")
                })

        return {
            "status": "success",
            "total_matches": len(matches),
            "matches": matches,
            "message": (
                "Matching buyers found."
                if matches
                else "No matching buyers found. Try another location or quantity."
            )
        }

    except (ValueError, TypeError) as error:
        return {
            "status": "error",
            "message": str(error),
            "matches": []
        }