# SolarSathi

**Is rooftop solar worth it for my house?** A free Telugu and English app that gives an Andhra Pradesh family a personal payback answer from their own electricity bill.

## Why it exists
Built from 6 household interviews in Andhra Pradesh (December 2026):
- No family without solar could estimate their savings or knew the subsidy amount.
- Everyone trusts neighbours over ads, so the app shows every assumption for checking.
- Some users are not comfortable with phones, so there are only 3 inputs and Telugu is the default.
- Myths stop people ("solar is only for big families"), so the app answers with the family's own numbers.

## How it works
1. The user picks their district, enters their monthly bill (or units) and says whether they have roof space.
2. `calc.py` downloads real solar output for that district from the EU JRC PVGIS service, sizes the system, applies the PM Surya Ghar subsidy (₹30,000 per kW for 2 kW, ₹18,000 for the 3rd kW, capped at ₹78,000) and works out the payback.
3. The answer is shown either as a table (version A) or as a plain-language explanation (version B). Visitors are split at random for the A/B test.
4. Below the answer, a payback **range** is shown (10th to 90th percentile from 2,000 Monte Carlo runs over cost, tariff, sunshine and residual bill), so families see the uncertainty instead of one exact-looking number.
5. Users rate how much they trust the answer and whether they understood it. Responses are saved to `feedback.csv`.

All numbers come from `calc.py`. The AI only explains them in plain words, and is told not to change them. Without an API key, a fixed template is used.

## Model validation (`python validate.py`)
The first model predicted a ₹0 bill after solar. The 2 interviewed adopters still pay ₹150–180 (from ₹1,200) and ₹400–500 (from ₹3,000), about 14% of the old bill, from fixed charges and duties. So the model overstated savings.

| Model | Mean absolute error in the after-solar bill | Payback for a ₹3,000 bill |
| --- | --- | --- |
| Original (no residual) | ₹308 per month | 5.1 years |
| Calibrated (14% residual) | ₹16 per month | 5.9 years |

Caveat: calibrated and checked on the same 2 households, so this removes a known bias. It is not proof of accuracy on new households. Each new adopter bill collected should be added to `validate.py`.

## Analyse the A/B test (`python ab_analysis.py feedback.csv`)
Compares trust (exact permutation test) and understanding (Fisher exact test) between the table and plain-language versions. With 5–10 users it reports the direction and says the sample is too small to prove a winner.

## Run it on your laptop
```
pip install -r requirements.txt
streamlit run app.py
```

## Put it online for free (gives you a link for your CV and LinkedIn)
1. Create a GitHub account and a new public repository called `solarsathi`. Upload `app.py`, `calc.py`, `requirements.txt` and this README.
2. Go to share.streamlit.io, sign in with GitHub, click **Create app**, choose the repository and `app.py`, then **Deploy**.
3. Optional, for AI explanations: in the app's **Settings > Secrets**, add `ANTHROPIC_API_KEY = "your-key"`.
4. Note: on Streamlit Cloud, `feedback.csv` is wiped when the app restarts. For your 5-user test, sit with each user and also write down their answers.

## The 5-user test (targets set in the interview report)
| Metric | Target |
| --- | --- |
| Finds their answer without help | 4 of 5 users |
| Time to answer | Under 2 minutes |
| Can repeat their saving and payback years | 4 of 5 users |
| Trust rating | Average 4 or more out of 5 |
| A/B: table vs plain language | Pick the winner on understanding and trust |

## Limits (be honest about these in interviews)
- System cost (₹65,000 per kW) and electricity price (₹6 per unit) are editable defaults, not quotes.
- Andhra Pradesh bills use slabs, so ₹/unit varies by household; entering units from the bill is more accurate than the bill amount.
- Surplus units exported to the grid are not counted as income, so savings are on the safe side.
- The 14% residual is calibrated on only 2 households whose system sizes were not recorded.
