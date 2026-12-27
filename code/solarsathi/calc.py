"""
SolarSathi calculation engine.

Every number the user sees comes from here, never from the AI.
The AI (in app.py) only explains these numbers in plain Telugu or English.

Assumptions are kept in one place (DEFAULTS) so the user can see and change them.
"""

import json
import urllib.request

# ---------------- ASSUMPTIONS (shown to the user, all editable in the app) ----------------
DEFAULTS = {
    "cost_per_kw": 65000,        # Rs per kW before subsidy (market range ~Rs 60,000-80,000)
    "tariff_per_unit": 6.0,      # Rs per unit (kWh) the household pays on average; best taken from the bill
    "daily_yield_fallback": 4.0, # kWh per kW per day if solar data cannot be downloaded
    "lifetime_years": 25,        # typical panel life
    "degradation": 0.005,        # panels lose ~0.5% output per year
    # Share of the bill that solar does NOT remove (fixed charges, duties, night use not fully netted).
    # Calibrated on the 2 interviewed adopters (see validate.py): Rs 1,200 -> ~165 (13.8%) and
    # Rs 3,000 -> ~450 (15.0%). Mean 14.4%, rounded to 14%. Only 2 households, so treat as provisional.
    "residual_fraction": 0.14,
}

# Uncertainty ranges used for the "likely between" payback range (see payback_range)
RANGES = {
    "cost_per_kw": (55000, 80000),     # market quotes vary by installer and brand
    "tariff_per_unit": (5.0, 8.0),     # slab tariffs differ by household
    "yield_factor": (0.88, 1.08),      # dust, shading, orientation vs PVGIS ideal
    "residual_fraction": (0.10, 0.18), # around the 2 calibration points
}

# PM Surya Ghar central subsidy for individual households (as published by MNRE, 2026)
#   Rs 30,000 per kW for the first 2 kW, Rs 18,000 for the 3rd kW, capped at Rs 78,000
def subsidy(kw: float) -> int:
    first_two = min(kw, 2) * 30000
    third = max(0, min(kw, 3) - 2) * 18000
    return int(min(first_two + third, 78000))


# District centres for the solar data lookup (latitude, longitude)
PLACES = {
    "Bhimavaram (West Godavari)": (16.54, 81.52),
    "Machilipatnam (Krishna)": (16.17, 81.13),
    "Guntur": (16.31, 80.44),
    "Vijayawada": (16.51, 80.65),
    "Visakhapatnam": (17.69, 83.22),
    "Tirupati": (13.63, 79.42),
    "Kurnool": (15.83, 78.04),
    "Hyderabad (Telangana)": (17.39, 78.49),
}


def daily_yield(lat: float, lon: float) -> tuple[float, bool]:
    """Average kWh produced per kW of panels per day, from the EU JRC PVGIS service.
    Returns (value, is_real_data). Falls back to a typical Andhra Pradesh value if offline."""
    url = ("https://re.jrc.ec.europa.eu/api/v5_2/PVcalc?"
           f"lat={lat}&lon={lon}&peakpower=1&loss=14&angle=15&aspect=0&outputformat=json")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.load(r)
        return round(data["outputs"]["totals"]["fixed"]["E_d"], 2), True
    except Exception:
        return DEFAULTS["daily_yield_fallback"], False


def recommend_kw(monthly_units: float, yield_per_kw_day: float) -> float:
    """Smallest system (in 0.5 kW steps, 1 to 10 kW) whose output covers the monthly use."""
    need = monthly_units / (yield_per_kw_day * 30)
    kw = max(1.0, round(need * 2 + 0.49) / 2)   # round up to the next 0.5 kW
    return min(kw, 10.0)


def payback(monthly_units: float, kw: float, yield_per_kw_day: float,
            cost_per_kw: float, tariff: float, lifetime: int, degradation: float,
            residual_fraction: float = DEFAULTS["residual_fraction"]) -> dict:
    """The core answer: cost, subsidy, saving and years to pay back.

    Savings are counted only for solar units the household itself would use (net metering offsets
    its own consumption). Surplus sent to the grid is NOT counted as income here, so the answer
    is on the safe side."""
    gross_cost = kw * cost_per_kw
    sub = subsidy(kw)
    net_cost = gross_cost - sub
    monthly_solar = kw * yield_per_kw_day * 30
    used_units = min(monthly_solar, monthly_units)
    old_bill = monthly_units * tariff
    uncovered = max(0, monthly_units - used_units) * tariff
    # Solar removes the offset units' cost, except the residual share real bills keep showing
    new_bill = uncovered + residual_fraction * used_units * tariff
    monthly_saving = old_bill - new_bill
    yearly_saving = monthly_saving * 12
    payback_years = net_cost / yearly_saving if yearly_saving > 0 else float("inf")
    lifetime_saving = sum(yearly_saving * (1 - degradation) ** y for y in range(lifetime))
    return {
        "kw": kw,
        "gross_cost": round(gross_cost),
        "subsidy": sub,
        "net_cost": round(net_cost),
        "monthly_solar_units": round(monthly_solar),
        "monthly_saving": round(monthly_saving),
        "new_monthly_bill": round(new_bill),
        "payback_years": round(payback_years, 1),
        "lifetime_saving": round(lifetime_saving),
        "surplus_units": round(max(0, monthly_solar - monthly_units)),
    }


def payback_range(monthly_units: float, yield_per_kw_day: float, n: int = 2000, seed: int = 7) -> dict:
    """Monte Carlo: sample the uncertain inputs in RANGES and return the 10th, 50th and 90th
    percentile payback years. The system size is fixed at the recommended size for the
    central yield, as an installer would quote it."""
    import random
    rng = random.Random(seed)
    kw = recommend_kw(monthly_units, yield_per_kw_day)
    out = []
    for _ in range(n):
        tariff = rng.uniform(*RANGES["tariff_per_unit"])
        r = payback(monthly_units, kw, yield_per_kw_day * rng.uniform(*RANGES["yield_factor"]),
                    rng.uniform(*RANGES["cost_per_kw"]), tariff,
                    DEFAULTS["lifetime_years"], DEFAULTS["degradation"],
                    rng.uniform(*RANGES["residual_fraction"]))
        out.append(r["payback_years"])
    out.sort()
    pick = lambda q: round(out[int(q * (n - 1))], 1)
    return {"kw": kw, "p10": pick(0.10), "p50": pick(0.50), "p90": pick(0.90)}


if __name__ == "__main__":
    # Quick check with the interview households (bill -> units at Rs 6/unit)
    for name, bill in [("Household A", 1200), ("Household B", 3000), ("Household C", 5000)]:
        units = bill / DEFAULTS["tariff_per_unit"]
        kw = recommend_kw(units, 4.3)
        r = payback(units, kw, 4.3, DEFAULTS["cost_per_kw"], DEFAULTS["tariff_per_unit"],
                    DEFAULTS["lifetime_years"], DEFAULTS["degradation"])
        print(name, r)
