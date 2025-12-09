import json
import os
from datetime import datetime
from langchain_core.tools import tool

@tool
def log_entry(input_text: str) -> None:
    """
    Appends an input string (e.g., user or system message) to the JSON memory log.
    Each entry is timestamped for traceability.
    """
    filepath="memory_log.json"
    # Create a new log entry
    entry = {
        "timestamp": datetime.now().isoformat(),
        "text": input_text.strip()
    }

    # Load existing data if available
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                data = []
        except json.JSONDecodeError:
            data = []
    else:
        data = []

    # Append the new entry
    data.append(entry)

    # Write back to file
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

@tool
def retrieve_all() -> str:
    """
    Retrieves all logged entries and returns them as a single formatted string.
    """
    filepath="memory_log.json"
    if not os.path.exists(filepath):
        return "No memory log found."

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return "Invalid memory format."
    except json.JSONDecodeError:
        return "Corrupted memory log."

    # Construct a formatted string
    logs = []
    for entry in data:
        ts = entry.get("timestamp", "unknown time")
        text = entry.get("text", "")
        logs.append(f"[{ts}] {text}")

    return "\n".join(logs)

@tool
def calculate_bmi(weight_kg: float, height_cm: float) -> float:
    """
    Calculate the Body Mass Index (BMI) given a person's weight and height.

    Parameters
    ----------
    weight_kg : float
        The person's weight in kilograms.
    height_cm : float
        The person's height in centimeters.

    Returns
    -------
    float
        The calculated BMI value, rounded to two decimal places.

    Raises
    ------
    ValueError
        If the provided weight or height is non-positive or unrealistic.
    """
    # Input validation for realistic human range
    if weight_kg <= 0 or height_cm <= 0:
        raise ValueError("Weight and height must be positive values.")
    if not (20 <= weight_kg <= 300):
        raise ValueError("Weight should be within a realistic human range (20-300 kg).")
    if not (100 <= height_cm <= 250):
        raise ValueError("Height should be within a realistic human range (100-250 cm).")

    # Convert height from centimeters to meters
    height_m = height_cm / 100

    # BMI formula: BMI = weight (kg) / [height (m)]^2
    bmi = weight_kg / (height_m ** 2)

    return round(bmi, 2)

@tool
def calculate_tdee(age: int, sex: str, weight_kg: float, height_cm: float, activity_level: str = "moderate") -> str:
    """
    Calculate TDEE (Total Daily Energy Expenditure) using the Mifflin-St Jeor equation
    and return results as a formatted string.

    Parameters
    ----------
    age : int
        User's age in years.
    sex : str
        'male' or 'female' (case-insensitive).
    weight_kg : float
        Body weight in kilograms.
    height_cm : float
        Height in centimeters.
    activity_level : str, optional
        One of ['sedentary', 'light', 'moderate', 'active', 'very_active'].

    Returns
    -------
    str
        A formatted string summarizing BMR, TDEE values.
    """
    print(f"[DEBUG] Calculating TDEE for: age={age}, sex={sex}, weight_kg={weight_kg}, height_cm={height_cm}, activity_level={activity_level}")

    # --- Validate inputs ---
    if weight_kg <= 0 or height_cm <= 0 or age <= 0:
        return "Error: Age, height, and weight must be positive numbers."

    # --- Standard activity multipliers ---
    activity_factors = {
        "sedentary": 1.2,       # little or no exercise
        "light": 1.375,         # light exercise 1–3 days/week
        "moderate": 1.55,       # moderate exercise 3–5 days/week
        "active": 1.725,        # hard exercise 6–7 days/week
        "very_active": 1.9      # very hard exercise / physical job
    }

    # Resolve multiplier
    level = activity_level.lower()
    if level not in activity_factors:
        return f"Error: Invalid activity level '{activity_level}'. Valid options: {list(activity_factors.keys())}"

    multiplier = activity_factors[level]

    # --- Compute BMR (Mifflin–St Jeor) ---
    base = (10 * weight_kg) + (6.25 * height_cm) - (5 * age)
    sex = sex.lower().strip()
    if sex == "male":
        bmr = base + 5
    elif sex == "female":
        bmr = base - 161
    else:
        bmr = base - 78  # approximate midpoint for unspecified gender

    # --- Compute TDEE ---
    tdee = bmr * multiplier

    # --- Generate formatted string ---
    result = (
        f"- BMR (Basal Metabolic Rate): {bmr:.2f} kcal/day\n"
        f"- TDEE (Total Daily Energy Expenditure): {tdee:.2f} kcal/day\n\n"
    )

    return result


FITNESS_TOOLS = [log_entry, retrieve_all, calculate_bmi, calculate_tdee]