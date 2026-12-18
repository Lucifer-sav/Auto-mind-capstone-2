import requests

NHTSA_RECALLS = "https://api.nhtsa.gov/recalls/recallsByVehicle"
VPIC_DECODE = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues"

def get_recalls(make: str, model: str, year: int):
    """Fetch US NHTSA recall records. Availability/coverage may vary outside the US."""
    response = requests.get(
        NHTSA_RECALLS,
        params={"make": make, "model": model, "modelYear": year},
        timeout=20,
        headers={"User-Agent": "AutoMind-RAG/1.0"}
    )
    response.raise_for_status()
    data = response.json()
    return data.get("results", [])

def decode_vin(vin: str, model_year: int | None = None):
    if not vin or len(vin.strip()) < 5:
        raise ValueError("Enter a valid VIN (at least 5 characters for partial decoding).")
    params = {"format": "json"}
    if model_year:
        params["modelyear"] = model_year
    response = requests.get(f"{VPIC_DECODE}/{vin.strip()}", params=params, timeout=20)
    response.raise_for_status()
    payload = response.json()
    results = payload.get("Results", [])
    return {row.get("Variable"): row.get("Value") for row in results if row.get("Value")}
