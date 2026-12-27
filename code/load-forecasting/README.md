# Day-ahead load forecasting: IIT Kanpur campus network

**Question:** can a machine learning model forecast tomorrow's campus load well enough to schedule a battery, and does it beat the simple rules an operator would use anyway?

**Why it matters:** in my feeder study, a battery charging on a fixed midday timer caused 6 hours of undervoltage, because campus load peaks in the afternoon. Charging to a forecast needs a forecast made the day before, so every input here is known by midnight.

## Data and cleaning
- Measured 5-minute load (kW), IIT Kanpur campus distribution network, August 2022 (Mendeley Data, DOI 10.17632/dyd858nvmc.1).
- 1,063 frozen-meter readings removed (same value for 1 hour or more), resampled to 15 minutes, days kept only if at least 90% complete: 22 usable days of 31.

## Method
- Inputs known the day before: time of day, day of week, weekend, load at the same time 1 and 2 days ago, 3-day average, yesterday's mean and peak.
- Compared against 2 operator rules: same time yesterday, and same time last week.
- Models: ridge regression and gradient boosting (scikit-learn).
- Walk-forward test: for each of the last 7 complete days, retrain on all earlier data and forecast the full day (96 values).

## Results (7 test days)
| Model | MAE (kW) | MAPE | Daily peak error |
| --- | --- | --- | --- |
| Same time yesterday | 351 | 6.0% | 7.3% |
| Same time last week | 331 | 5.6% | 5.6% |
| Ridge regression | **301** | **5.2%** | **4.0%** |
| Gradient boosting | 329 | 5.6% | 4.6% |

- Ridge cut error 9% against the best rule and daily peak error from 5.6% to 4.0%.
- Gradient boosting did no better than the weekly rule with about 2 weeks of training data, so the simpler model was chosen.
- The 3-day average and day of week were the most useful inputs (permutation importance).

## Limits
- One month and 7 test days, so the results are indicative, not final.
- No weather data; temperature and humidity would likely help, especially on hot days.
- A design choice: last week's load is used as a rule but not as a model input, because it would cost a full week of the 22 days of training data.

## Run it
Download `IITK_Load_Profile_Data.csv` from Mendeley Data (DOI 10.17632/dyd858nvmc.1), put it next to the script, `pip install pandas scikit-learn matplotlib`, then `python load_forecast.py` (in Colab it asks you to upload the CSV). It prints the table, saves `forecast_test_week.png` and `results.json`.
