"""
Back-test: does calc.py predict what real solar households actually pay?

Ground truth is the 2 interviewed households that already have rooftop solar
(SolarSathi interview report, Dec 2026). Their system sizes were not recorded, so the
model sizes the system the way it would for a new user. Run:  python validate.py
"""
from calc import DEFAULTS, payback, recommend_kw

TARIFF, YIELD = DEFAULTS["tariff_per_unit"], 4.3  # 4.3 = typical PVGIS value for coastal Andhra

# name, bill before solar (Rs/month), bill after solar reported (low, high)
ADOPTERS = [
    ("H5 (adopter)", 1200, (150, 180)),
    ("H6 (adopter)", 3000, (400, 500)),
]

def run(residual):
    rows = []
    for name, before, (lo, hi) in ADOPTERS:
        units = before / TARIFF
        kw = recommend_kw(units, YIELD)
        r = payback(units, kw, YIELD, DEFAULTS["cost_per_kw"], TARIFF,
                    DEFAULTS["lifetime_years"], DEFAULTS["degradation"], residual)
        mid = (lo + hi) / 2
        rows.append((name, before, f"{lo}-{hi}", r["new_monthly_bill"], r["new_monthly_bill"] - mid,
                     r["payback_years"]))
    return rows

if __name__ == "__main__":
    print("Residual share implied by each household:",
          [round(((lo + hi) / 2) / b, 3) for _, b, (lo, hi) in ADOPTERS])
    for label, res in [("Original model (no residual)", 0.0),
                       ("Calibrated model (residual 14%)", DEFAULTS["residual_fraction"])]:
        print(f"\n{label}")
        print(f"{'household':16} {'before':>7} {'actual after':>13} {'predicted':>10} {'error':>7} {'payback':>8}")
        errs = []
        for n, b, act, pred, err, pb in run(res):
            errs.append(abs(err))
            print(f"{n:16} {b:7} {act:>13} {pred:10} {err:+7.0f} {pb:8}")
        print(f"mean absolute error: Rs {sum(errs)/len(errs):.0f} per month")
    print("\nCaveat: calibrated and tested on the same 2 households, so this shows the original "
          "bias, not out-of-sample accuracy. More adopter bills are needed.")
