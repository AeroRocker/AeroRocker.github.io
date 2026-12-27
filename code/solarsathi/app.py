"""
SolarSathi - "Is rooftop solar worth it for MY house?"

Built from 6 household interviews in Andhra Pradesh (Dec 2026). What they told us:
  1. Nobody knew their own savings or the subsidy amount  -> give a personal payback answer
  2. Everyone trusts neighbours over ads                  -> show every assumption so it can be checked
  3. Some are not comfortable with phones                 -> few inputs, Telugu by default
  4. Myths ("solar is only for big families")             -> answer with their own numbers

Run locally:   pip install -r requirements.txt   then   streamlit run app.py
AI explanation (optional): set ANTHROPIC_API_KEY in Streamlit secrets or the environment.
Without it, the app uses a fixed template, so it always works.
"""

import csv
import os
import random
from datetime import datetime

import streamlit as st

from calc import DEFAULTS, PLACES, daily_yield, payback, payback_range, recommend_kw

st.set_page_config(page_title="SolarSathi", page_icon="☀️", layout="centered")

# ---------------- TEXT IN BOTH LANGUAGES ----------------
T = {
    "te": {
        "title": "సోలార్ సాథీ",
        "tag": "మీ ఇంటికి రూఫ్‌టాప్ సోలార్ లాభమా? మీ కరెంట్ బిల్ బట్టి 1 నిమిషంలో తెలుసుకోండి.",
        "place": "మీ ఊరు / జిల్లా",
        "bill_or_units": "మీకు ఏది తెలుసు?",
        "bill": "నెల కరెంట్ బిల్ (₹)",
        "units": "నెలకు వాడే యూనిట్లు (బిల్ మీద ఉంటుంది)",
        "roof": "ఇంటి పైకప్పు మీద ఖాళీ స్థలం ఉందా?",
        "roof_opts": ["ఉంది (కాంక్రీట్ పైకప్పు)", "ఉంది (రేకుల షెడ్)", "లేదు"],
        "go": "లెక్క చూపించు",
        "no_roof": "పైకప్పు మీద స్థలం లేకపోతే ఇప్పుడు సోలార్ పెట్టలేరు. కొత్త ఇల్లు కడితే, అప్పుడే సోలార్ కోసం స్థలం ఉంచండి.",
        "tin": "రేకుల షెడ్ మీద ప్యానెల్స్ పెట్టొచ్చు, కానీ ప్రతి 15 రోజులకు కడగడానికి సులువుగా ఎక్కగలిగేలా చూసుకోండి. కడగకపోతే ఉత్పత్తి తగ్గుతుంది.",
        "size": "సూచించిన సిస్టమ్", "cost": "మొత్తం ఖర్చు", "sub": "ప్రభుత్వ సబ్సిడీ (PM సూర్య ఘర్)",
        "net": "మీరు కట్టాల్సింది", "save": "నెలకు ఆదా", "newbill": "కొత్త నెల బిల్ (సుమారు)",
        "pay": "పెట్టుబడి తిరిగి వచ్చే కాలం", "range": "ఖర్చు, కరెంట్ ధర, ఎండ మారితే ఎక్కువగా {a} నుండి {b} సంవత్సరాల మధ్య", "life": "25 ఏళ్లలో మొత్తం ఆదా", "years": "సంవత్సరాలు",
        "assume": "ఈ లెక్కలు ఎలా వచ్చాయి? (మీ పక్కింటి వాళ్ళతో పోల్చి చూడండి)",
        "fb": "మీ అభిప్రాయం", "fb_trust": "ఈ జవాబు ఎంత నమ్మదగినది అనిపించింది?",
        "fb_understood": "మీ ఆదా, తిరిగి వచ్చే కాలం మీకు అర్థమయ్యాయా?", "fb_send": "పంపండి",
        "fb_thanks": "ధన్యవాదాలు!", "yes": "అవును", "no": "లేదు",
        "official": "సబ్సిడీ వివరాలు అధికారిక వెబ్‌సైట్‌లో చూడండి: pmsuryaghar.gov.in",
    },
    "en": {
        "title": "SolarSathi",
        "tag": "Is rooftop solar worth it for your house? Find out from your own electricity bill in 1 minute.",
        "place": "Your town / district",
        "bill_or_units": "Which do you know?",
        "bill": "Monthly electricity bill (₹)",
        "units": "Units used per month (printed on the bill)",
        "roof": "Is there free space on your roof?",
        "roof_opts": ["Yes (concrete roof)", "Yes (tin-sheet shed)", "No"],
        "go": "Show my numbers",
        "no_roof": "Without free roof space, solar is not possible right now. If you build a new house, plan roof space for solar.",
        "tin": "Panels can go on a tin-sheet shed, but make sure you can reach them to clean every 15 days. Dirty panels produce less.",
        "size": "Suggested system", "cost": "Total cost", "sub": "Government subsidy (PM Surya Ghar)",
        "net": "You pay", "save": "Saving per month", "newbill": "New monthly bill (approx.)",
        "pay": "Money back in", "range": "If cost, electricity price and sunshine vary, most likely between {a} and {b} years", "life": "Total saving over 25 years", "years": "years",
        "assume": "How were these numbers worked out? (compare them with a neighbour who has solar)",
        "fb": "Your feedback", "fb_trust": "How much do you trust this answer?",
        "fb_understood": "Did you understand your saving and payback time?", "fb_send": "Send",
        "fb_thanks": "Thank you!", "yes": "Yes", "no": "No",
        "official": "Check subsidy details on the official website: pmsuryaghar.gov.in",
    },
}

# ---------------- A/B TEST: each visitor gets one answer format ----------------
if "variant" not in st.session_state:
    st.session_state.variant = random.choice(["A_table", "B_plain"])
variant = st.sidebar.selectbox("Answer format (for testing)", ["A_table", "B_plain"],
                               index=["A_table", "B_plain"].index(st.session_state.variant))

lang = st.radio("భాష / Language", ["te", "en"], horizontal=True,
                format_func=lambda x: "తెలుగు" if x == "te" else "English")
t = T[lang]

st.title(t["title"])
st.write(t["tag"])

# ---------------- INPUTS (kept to 3, as interviews showed phone comfort varies) ----------------
place = st.selectbox(t["place"], list(PLACES))
mode = st.radio(t["bill_or_units"], [t["bill"], t["units"]], horizontal=True)
if mode == t["bill"]:
    bill = st.number_input(t["bill"], min_value=100, max_value=50000, value=1500, step=100)
    units = None
else:
    units = st.number_input(t["units"], min_value=20, max_value=5000, value=250, step=10)
    bill = None
roof = st.radio(t["roof"], t["roof_opts"])

with st.expander("⚙️ " + ("అంచనాలు మార్చండి" if lang == "te" else "Change assumptions")):
    cost_per_kw = st.number_input("₹ / kW", 40000, 120000, DEFAULTS["cost_per_kw"], 1000)
    tariff = st.number_input("₹ / unit", 2.0, 15.0, DEFAULTS["tariff_per_unit"], 0.5)


@st.cache_data(show_spinner=False)
def get_yield(lat, lon):
    return daily_yield(lat, lon)


def explain_with_ai(r, lang, plain):
    """Optional: Claude explains the numbers. It is told to use ONLY these numbers."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        try:
            key = st.secrets.get("ANTHROPIC_API_KEY")
        except Exception:  # no secrets file: fall back to the template
            key = None
    if not key:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        language = "simple spoken Telugu" if lang == "te" else "simple English"
        prompt = (f"Explain these rooftop solar results to an Indian village family in {language}, in 4 short sentences. "
                  f"Use ONLY these numbers, do not add or change any: {r}. Mention the subsidy, what they pay, "
                  f"the monthly saving and when the money comes back. No jargon like kW without explaining it.")
        msg = client.messages.create(model="claude-haiku-5-5", max_tokens=400,
                                     messages=[{"role": "user", "content": prompt}])
        return msg.content[0].text
    except Exception:
        return None


def template_text(r, lang):
    if lang == "te":
        return (f"మీ ఇంటికి {r['kw']} kW సోలార్ సరిపోతుంది. మొత్తం ఖర్చు ₹{r['gross_cost']:,}, "
                f"అందులో ప్రభుత్వం ₹{r['subsidy']:,} సబ్సిడీ ఇస్తుంది, కాబట్టి మీరు కట్టాల్సింది ₹{r['net_cost']:,}. "
                f"ప్రతి నెలా సుమారు ₹{r['monthly_saving']:,} ఆదా అవుతుంది. "
                f"సుమారు {r['payback_years']} సంవత్సరాల్లో మీ డబ్బు తిరిగి వస్తుంది, తర్వాత ఆదా అంతా మీదే.")
    return (f"A {r['kw']} kW system suits your house. It costs ₹{r['gross_cost']:,}; the government pays "
            f"₹{r['subsidy']:,}, so you pay ₹{r['net_cost']:,}. You save about ₹{r['monthly_saving']:,} a month, "
            f"so your money comes back in about {r['payback_years']} years. After that, the saving is yours.")


if st.button(t["go"], type="primary"):
    if roof == t["roof_opts"][2]:
        st.warning(t["no_roof"])
        st.stop()
    lat, lon = PLACES[place]
    y, real = get_yield(lat, lon)
    monthly_units = units if units else bill / tariff
    kw = recommend_kw(monthly_units, y)
    r = payback(monthly_units, kw, y, cost_per_kw, tariff, DEFAULTS["lifetime_years"], DEFAULTS["degradation"])
    rng = payback_range(monthly_units, y)
    st.session_state.result = r

    if variant == "A_table":
        st.table({
            ("అంశం" if lang == "te" else "Item"): [t["size"], t["cost"], t["sub"], t["net"], t["save"], t["newbill"], t["pay"], t["life"]],
            ("విలువ" if lang == "te" else "Value"): [f"{r['kw']} kW", f"₹{r['gross_cost']:,}", f"₹{r['subsidy']:,}",
                                                    f"₹{r['net_cost']:,}", f"₹{r['monthly_saving']:,}", f"₹{r['new_monthly_bill']:,}",
                                                    f"{r['payback_years']} {t['years']}", f"₹{r['lifetime_saving']:,}"],
        })
    else:
        st.success(explain_with_ai(r, lang, True) or template_text(r, lang))

    st.caption(t["range"].format(a=rng["p10"], b=rng["p90"]))

    if roof == t["roof_opts"][1]:
        st.info(t["tin"])

    with st.expander(t["assume"]):
        st.write(f"- Solar output at {place}: {y} units per kW per day "
                 f"({'PVGIS satellite data' if real else 'typical Andhra Pradesh value, offline'})")
        st.write(f"- System cost: ₹{cost_per_kw:,} per kW before subsidy")
        st.write(f"- Electricity price: ₹{tariff} per unit")
        st.write("- Subsidy: ₹30,000 per kW for the first 2 kW, ₹18,000 for the 3rd kW, at most ₹78,000 (PM Surya Ghar)")
        st.write("- Only solar you use yourself is counted as saving; extra units sent to the grid are not counted, so this is on the safe side.")
        st.write(f"- About {int(DEFAULTS['residual_fraction']*100)}% of the bill stays after solar (fixed charges and duties), as seen in real bills of solar households in Gorlamudi.")
        st.write(f"- {t['official']}")

# ---------------- FEEDBACK (the success metrics for the 5-user test) ----------------
if "result" in st.session_state:
    st.divider()
    st.subheader(t["fb"])
    trust = st.slider(t["fb_trust"], 1, 5, 3)
    understood = st.radio(t["fb_understood"], [t["yes"], t["no"]], horizontal=True)
    if st.button(t["fb_send"]):
        new = not os.path.exists("feedback.csv")
        with open("feedback.csv", "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "variant", "language", "place", "kw", "payback_years", "trust_1to5", "understood"])
            r = st.session_state.result
            w.writerow([datetime.now().isoformat(timespec="seconds"), variant, lang, place, r["kw"],
                        r["payback_years"], trust, understood])
        st.success(t["fb_thanks"])
