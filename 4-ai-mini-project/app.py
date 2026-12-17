"""Travel Itinerary Planner (Assignment AI-21).

Streamlit + Pandas + Groq. Places, fees, hours and all totals come from the CSV
and are computed in pandas. The AI only orders places into days and writes notes.
Every AI plan is validated in Python before it is shown.
"""
import json
import os

import pandas as pd
import streamlit as st
from groq import Groq

# ---------------------------------------------------------------- constants
MODEL_NAME = "openai/gpt-oss-20b"
MAX_HOURS_PER_DAY = 8
MAX_ATTEMPTS = 3
MAX_CANDIDATES = 40
REQUIRED_COLUMNS = ["place_id", "city", "attraction", "type", "entry_fee", "visit_hours", "open_days"]
SAMPLE_PATH = os.path.join("data", "attractions.csv")
def ensure_sample_data():
    """Create data/attractions.csv on first run (e.g. fresh Streamlit Cloud deploy)."""
    if not os.path.exists(SAMPLE_PATH):
        import subprocess, sys
        subprocess.run([sys.executable, "generate_data.py"], check=True)

ITINERARY_PROMPT = """You are a careful travel-itinerary assistant.
Plan a {days}-day trip to {city}. Traveller interests: {interests}.

RULES (all are checked by code; a plan that breaks any rule is rejected):
1. Use ONLY place_id values from CANDIDATES. Never invent a place.
2. For each day, use ONLY place_ids listed in that day's "allowed_place_ids" (they are open that weekday).
3. The sum of visit_hours of the places in one day must NOT exceed {max_hours}.
4. Each place_id may appear at most once in the whole trip.
5. The sum of entry_fee of all chosen places must NOT exceed {budget} INR.
6. Return one object for every day number 1 to {days}. A day may have an empty "places" list only if nothing suitable is left.
7. Never break a rule just to fill a day; fewer places is fine.
8. "notes" = 1 or 2 short practical tips for that day (best visiting order, rest breaks). Do not mention fees, timings or facts that are not in the data.

OUTPUT FORMAT: return ONLY raw JSON, no markdown, no code fences, no extra text.
It must be a list of objects with exactly these keys:
[{{"day": 1, "places": ["A0001", "A0002"], "notes": "text"}}]
"places" contains place_id strings only.

CANDIDATES (JSON): {candidates}

TRIP DAYS (JSON): {day_info}
"""

REPAIR_PROMPT = """Your previous plan was REJECTED by the Python validator.

PREVIOUS PLAN:
{previous_plan}

VIOLATIONS:
{violations}

Fix every violation and return a corrected plan. Keep all the rules and the same output format: ONLY a raw JSON list, no code fences, no extra text."""

SUMMARY_PROMPT = """Write a short, friendly trip summary for sharing: 3 to 5 sentences, plain text, no markdown, no lists.
Use ONLY the facts below. Do not invent attractions, prices, timings or any number.

City: {city}
Days planned: {days}
Number of places: {place_count}
Total entry cost (INR): {total_cost}

Day-wise plan:
{plan_text}
"""

RESPONSIBLE_AI_NOTE = (
    "Places, fees and hours come only from the uploaded dataset. All totals are computed in code "
    "and every plan is validated in Python. AI writes notes and summary text only. Timings and fees "
    "must be verified before travel. Use synthetic data only; do not upload personal or confidential data."
)

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULL_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_LOOKUP = {}
for _i, _d in enumerate(WEEKDAYS):
    DAY_LOOKUP[_d.lower()] = _i
    DAY_LOOKUP[FULL_NAMES[_i]] = _i

# Maps the tag at the start of each validation error to a readable check name.
CHECK_LABELS = {
    "[FORMAT]": "AI output is a valid JSON list (day, places, notes)",
    "[DAYS]": "Day numbers valid, unique and within requested days",
    "[INVENTED]": "Every place_id exists in the candidate list",
    "[DUPLICATE]": "No place appears twice in the trip",
    "[CLOSED]": "No place is scheduled on a closed weekday",
    "[HOURS]": f"Each day has at most {MAX_HOURS_PER_DAY} visit hours",
    "[BUDGET]": "Total entry cost is within budget",
}


# ---------------------------------------------------------------- helpers
def get_api_key():
    """Read the key from Streamlit secrets or the environment (never hardcoded)."""
    key = None
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets.toml present
        key = None
    return key or os.getenv("GROQ_API_KEY")


def parse_open_days(value):
    """Return a set of weekday numbers (Mon=0) or None if the value cannot be parsed.

    Supports "Daily", ranges ("Tue-Sun", en dash, wrap-around "Sat-Mon") and lists ("Mon,Wed,Fri").
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().lower().replace("–", "-").replace("—", "-")
    if not text:
        return None
    if text == "daily":
        return set(range(7))
    days = set()
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            pieces = [p.strip() for p in part.split("-")]
            if len(pieces) != 2 or pieces[0] not in DAY_LOOKUP or pieces[1] not in DAY_LOOKUP:
                return None
            i, end = DAY_LOOKUP[pieces[0]], DAY_LOOKUP[pieces[1]]
            days.add(i)
            while i != end:  # wrap-around safe
                i = (i + 1) % 7
                days.add(i)
        elif part in DAY_LOOKUP:
            days.add(DAY_LOOKUP[part])
        else:
            return None
    return days


def load_and_clean(source):
    """Read the CSV, validate columns, coerce numbers, drop bad rows. Stops the app on fatal errors."""
    try:
        raw = pd.read_csv(source, dtype=str)
    except FileNotFoundError:
        st.error("Sample file data/attractions.csv not found. Run `python generate_data.py` first.")
        st.stop()
    except pd.errors.EmptyDataError:
        st.error("The file is empty.")
        st.stop()
    except Exception as exc:
        st.error(f"The file could not be read as CSV: {exc}")
        st.stop()

    raw.columns = [str(c).strip() for c in raw.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        st.error(f"Missing required column(s): {', '.join(missing)}. Required: {', '.join(REQUIRED_COLUMNS)}")
        st.stop()
    if raw.empty:
        st.error("The file has headers but no data rows.")
        st.stop()

    df = raw[REQUIRED_COLUMNS].copy()
    for col in ["place_id", "city", "attraction", "type", "open_days"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    df["entry_fee"] = pd.to_numeric(df["entry_fee"], errors="coerce")
    df["visit_hours"] = pd.to_numeric(df["visit_hours"], errors="coerce")

    bad = (
        (df["place_id"] == "") | (df["attraction"] == "")
        | df["entry_fee"].isna() | df["visit_hours"].isna()
        | (df["entry_fee"] < 0) | (df["visit_hours"] <= 0)
    )
    if bad.sum() > 0:
        st.warning(f"Dropped {int(bad.sum())} row(s) with a missing/invalid place_id, attraction, entry_fee or visit_hours.")
    df = df[~bad]

    dup = df.duplicated("place_id", keep="first")
    if dup.sum() > 0:
        st.warning(f"Found {int(dup.sum())} duplicate place_id value(s); kept the first of each.")
    df = df[~dup].reset_index(drop=True)

    if df.empty:
        st.error("No valid rows left after cleaning.")
        st.stop()

    df["city_key"] = df["city"].str.lower()
    df["open_set"] = df["open_days"].apply(parse_open_days)
    return df


def select_candidates(df, city, interests, budget, weekdays):
    """Filter in pandas. Returns (candidates, found_count, notes, empty_reason)."""
    notes = {"too_long": [], "bad_open": []}
    d = df[df["city_key"] == city.strip().lower()]
    if d.empty:
        return d, 0, notes, f"No attractions found for {city}."
    if interests:
        d = d[d["type"].isin(interests)]
        if d.empty:
            return d, 0, notes, f"{city} has no attractions of the selected type(s): {', '.join(interests)}."
    cheap = d[d["entry_fee"] <= budget]
    if cheap.empty:
        return cheap, 0, notes, (f"Your budget (INR {budget:,.0f}) is lower than every entry fee "
                                 f"(cheapest is INR {d['entry_fee'].min():,.0f}).")
    d = cheap

    notes["too_long"] = d[d["visit_hours"] > MAX_HOURS_PER_DAY]["place_id"].tolist()
    d = d[d["visit_hours"] <= MAX_HOURS_PER_DAY]
    notes["bad_open"] = d[d["open_set"].isna()]["place_id"].tolist()
    d = d[d["open_set"].notna()]
    trip_days = set(weekdays)
    d = d[d["open_set"].apply(lambda s: bool(s & trip_days))]
    if d.empty:
        return d, 0, notes, "No matching attraction is open on any day of your trip (or all are longer than 8 hours)."

    found = len(d)
    # Cap at MAX_CANDIDATES: cheapest per type first (round-robin over types by fee).
    d = d.sort_values(["entry_fee", "place_id"]).copy()
    d["_rank"] = d.groupby("type").cumcount()
    d = d.sort_values(["_rank", "entry_fee", "place_id"]).head(MAX_CANDIDATES).drop(columns="_rank")
    return d.reset_index(drop=True), found, notes, ""


def strip_fences(text):
    t = (text or "").strip()
    if t.startswith("```"):
        lines = t.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    return t


def parse_plan(text):
    """Parse the AI reply. Returns (plan, error). Rejects anything but the exact structure."""
    try:
        plan = json.loads(strip_fences(text))
    except (ValueError, TypeError):
        return None, "reply is not valid JSON"
    if not isinstance(plan, list):
        return None, "JSON must be a list of day objects"
    for item in plan:
        if not isinstance(item, dict) or set(item.keys()) != {"day", "places", "notes"}:
            return None, 'each item must be an object with exactly the keys "day", "places", "notes"'
        if isinstance(item["day"], bool) or not isinstance(item["day"], int):
            return None, '"day" must be an integer'
        if not isinstance(item["places"], list) or not all(isinstance(p, str) for p in item["places"]):
            return None, '"places" must be a list of place_id strings'
        if not isinstance(item["notes"], str):
            return None, '"notes" must be a string'
    return plan, ""


def validate_plan(plan, cand, weekdays, n_days, budget):
    """Return a list of error strings (empty list = plan is valid). All numbers come from the CSV."""
    errors = []
    idx = cand.set_index("place_id")
    nums = [p["day"] for p in plan]

    if len(plan) > n_days:
        errors.append(f"[DAYS] plan has {len(plan)} days but only {n_days} were requested")
    for n in nums:
        if n < 1 or n > n_days:
            errors.append(f"[DAYS] invalid day number {n} (must be 1 to {n_days})")
    for n in sorted(set(nums)):
        if nums.count(n) > 1:
            errors.append(f"[DAYS] day {n} appears more than once")

    seen, total_cost = set(), 0.0
    for p in plan:
        d, day_hours = p["day"], 0.0
        for pid in p["places"]:
            if pid not in idx.index:
                errors.append(f"[INVENTED] place_id {pid} (day {d}) is not in the candidate list")
                continue
            if pid in seen:
                errors.append(f"[DUPLICATE] place_id {pid} appears more than once in the trip")
                continue
            seen.add(pid)
            row = idx.loc[pid]
            if 1 <= d <= n_days and weekdays[d - 1] not in row["open_set"]:
                errors.append(f"[CLOSED] {pid} ({row['attraction']}) is closed on {WEEKDAYS[weekdays[d - 1]]} (day {d})")
            day_hours += float(row["visit_hours"])
            total_cost += float(row["entry_fee"])
        if day_hours > MAX_HOURS_PER_DAY:
            errors.append(f"[HOURS] day {d} totals {day_hours:g} hours; the maximum is {MAX_HOURS_PER_DAY}")

    if total_cost > budget:
        errors.append(f"[BUDGET] total entry cost INR {total_cost:g} exceeds the budget INR {budget:g}")

    # Fewer days are allowed only when no unused place could still fill the missing day.
    remaining = budget - total_cost
    for n in range(1, n_days + 1):
        if n not in nums:
            usable = [pid for pid in idx.index
                      if pid not in seen and weekdays[n - 1] in idx.loc[pid, "open_set"]
                      and idx.loc[pid, "entry_fee"] <= remaining]
            if usable:
                errors.append(f"[DAYS] day {n} is missing although unused places open that day still fit the budget")
    return errors


def call_groq(client, prompt):
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_completion_tokens=4096,
    )
    return resp.choices[0].message.content or ""


def generate_valid_plan(client, cand, weekdays, dates, city, n_days, budget, interests):
    """Ask the AI, validate in Python, retry with REPAIR_PROMPT. Returns plan or None."""
    cols = ["place_id", "attraction", "type", "entry_fee", "visit_hours"]  # data minimisation
    day_info = []
    for i, wd in enumerate(weekdays):
        allowed = cand[cand["open_set"].apply(lambda s: wd in s)]["place_id"].tolist()
        day_info.append({"day": i + 1, "weekday": WEEKDAYS[wd], "allowed_place_ids": allowed})

    base = ITINERARY_PROMPT.format(
        days=n_days, city=city, interests=", ".join(interests) if interests else "all types",
        max_hours=MAX_HOURS_PER_DAY, budget=f"{budget:g}",
        candidates=cand[cols].to_json(orient="records"), day_info=json.dumps(day_info),
    )
    prompt = base
    for attempt in range(1, MAX_ATTEMPTS + 1):
        st.info(f"Attempt {attempt} of {MAX_ATTEMPTS}: asking the AI for an itinerary...")
        try:
            text = call_groq(client, prompt)
        except Exception as exc:
            st.warning(f"Groq API error on attempt {attempt}: {exc}")
            continue
        plan, err = parse_plan(text)
        errors = [f"[FORMAT] {err}"] if err else validate_plan(plan, cand, weekdays, n_days, budget)
        if not errors:
            return sorted(plan, key=lambda p: p["day"])
        st.warning(f"Attempt {attempt} rejected by validation:\n" + "\n".join(f"- {e}" for e in errors))
        prompt = base + "\n\n" + REPAIR_PROMPT.format(
            previous_plan=(text or "")[:3000], violations="\n".join(f"- {e}" for e in errors))
    return None


def day_numbers(plan, cand, i):
    """Pandas-computed rows and totals for plan item i."""
    ids = plan[i]["places"]
    rows = cand.set_index("place_id").loc[ids] if ids else cand.iloc[0:0].set_index("place_id")
    return rows, float(rows["entry_fee"].sum()), float(rows["visit_hours"].sum())


def build_report(res):
    """Plain-text itinerary for the download button."""
    cand, plan = res["cand"], res["plan"]
    lines = [f"TRAVEL ITINERARY - {res['city']}", f"Budget: INR {res['budget']:,.0f}", ""]
    grand = 0.0
    for i, p in enumerate(plan):
        rows, cost, hours = day_numbers(plan, cand, i)
        grand += cost
        date = res["dates"][p["day"] - 1]
        lines.append(f"Day {p['day']} - {date.strftime('%A, %d %b %Y')}")
        for pid, r in rows.iterrows():
            lines.append(f"  - {r['attraction']} ({r['type']}) | fee INR {r['entry_fee']:g} | {r['visit_hours']:g} h")
        if rows.empty:
            lines.append("  - (no place scheduled)")
        lines.append(f"  Day cost: INR {cost:g} | Day hours: {hours:g}")
        lines.append(f"  Notes: {p['notes']}")
        lines.append("")
    lines += [f"Grand total: INR {grand:g}", f"Budget remaining: INR {res['budget'] - grand:g}", "",
              "Trip summary:", res.get("summary") or "(not generated)", "", "Note: " + RESPONSIBLE_AI_NOTE]
    return "\n".join(lines)


def render_result(res, client):
    cand, plan = res["cand"], res["plan"]
    st.subheader(f"Your {len(plan)}-day itinerary for {res['city']}")
    if len(plan) < res["n_days"]:
        st.info("Fewer days than requested: there are not enough matching attractions to fill every day.")

    grand_cost = 0.0
    for i, p in enumerate(plan):
        rows, cost, hours = day_numbers(plan, cand, i)
        grand_cost += cost
        date = res["dates"][p["day"] - 1]
        with st.container(border=True):
            st.markdown(f"### Day {p['day']} - {date.strftime('%A, %d %b %Y')}")
            if rows.empty:
                st.caption("No suitable place for this day.")
            else:
                show = rows.reset_index()[["attraction", "type", "entry_fee", "visit_hours"]]
                show.columns = ["Attraction", "Type", "Entry fee (INR)", "Visit hours"]
                st.dataframe(show, hide_index=True, use_container_width=True)
            c1, c2 = st.columns(2)
            c1.metric("Day entry cost (INR)", f"{cost:g}")
            c2.metric("Day hours", f"{hours:g} / {MAX_HOURS_PER_DAY}")
            st.write(f"**AI notes:** {p['notes']}")

    m1, m2 = st.columns(2)
    m1.metric("Grand total entry cost (INR)", f"{grand_cost:g}")
    m2.metric("Budget remaining (INR)", f"{res['budget'] - grand_cost:g}")

    st.markdown("**Validation checks**")
    st.dataframe(pd.DataFrame({"Check": list(CHECK_LABELS.values()), "Result": ["Passed"] * len(CHECK_LABELS)}),
                 hide_index=True, use_container_width=True)

    st.markdown("**Trip summary (AI)**")
    if st.button("Generate trip summary"):
        plan_text = "\n".join(
            f"Day {p['day']}: " + (", ".join(day_numbers(plan, cand, i)[0]["attraction"]) or "free day")
            for i, p in enumerate(plan))
        prompt = SUMMARY_PROMPT.format(
            city=res["city"], days=len(plan), place_count=sum(len(p["places"]) for p in plan),
            total_cost=f"{grand_cost:g}", plan_text=plan_text)
        try:
            res["summary"] = call_groq(client, prompt).strip()
            if not res["summary"]:
                st.warning("The AI returned an empty summary. Please try again.")
        except Exception as exc:
            st.warning(f"Could not generate the summary: {exc}")
    if res.get("summary"):
        st.write(res["summary"])

    st.download_button("Download itinerary (.txt)", data=build_report(res),
                       file_name="itinerary.txt", mime="text/plain")


# ---------------------------------------------------------------- app
def main():
    st.set_page_config(page_title="Travel Itinerary Planner", page_icon="🧭", layout="wide")
    st.title("🧭 Travel Itinerary Planner")
    st.caption("Day-wise trips built only from your attractions CSV, validated in Python.")

    api_key = get_api_key()
    if not api_key:
        st.error("GROQ_API_KEY is missing. Add it to .streamlit/secrets.toml or set the environment variable.")
        st.stop()
    client = Groq(api_key=api_key)

    st.header("1. Data")
    use_sample = st.checkbox("Use sample data")
    uploaded = st.file_uploader("Upload attractions.csv", type=["csv"])
    if use_sample:
        source = SAMPLE_PATH
    elif uploaded is not None:
        source = uploaded
    else:
        st.info("Upload attractions.csv or tick 'Use sample data'.")
        st.stop()

    df = load_and_clean(source)
    st.dataframe(df[REQUIRED_COLUMNS], use_container_width=True, hide_index=True)

    with st.sidebar:
        st.header("Traveller inputs")
        cities = sorted(df[df["city"] != ""].groupby("city_key")["city"].first().tolist())
        if not cities:
            st.error("No city values in the data.")
            st.stop()
        city = st.selectbox("City", cities)
        n_days = int(st.number_input("Number of days", min_value=1, max_value=7, value=3, step=1))
        budget = float(st.number_input("Total budget for entry fees (INR)", min_value=0.0, value=2000.0, step=100.0))
        types = sorted(t for t in df["type"].unique() if t)
        interests = st.multiselect("Interests", types)
        start = st.date_input("Trip start date")
        generate = st.button("Generate itinerary", type="primary")

    if generate:
        st.session_state.pop("result", None)
        dates = [pd.Timestamp(start) + pd.Timedelta(days=i) for i in range(n_days)]
        weekdays = [d.weekday() for d in dates]
        cand, found, notes, reason = select_candidates(df, city, interests, budget, weekdays)
        if reason:
            st.warning(reason)
        else:
            st.success(f"Candidate attractions found: {found} (sending {len(cand)} to the AI, max {MAX_CANDIDATES}).")
            if notes["too_long"]:
                st.info(f"Excluded (visit longer than {MAX_HOURS_PER_DAY} hours): {', '.join(notes['too_long'])}")
            if notes["bad_open"]:
                st.warning("Unparseable open_days, treated as NOT open: " + ", ".join(notes["bad_open"]))
            plan = generate_valid_plan(client, cand, weekdays, dates, city, n_days, budget, interests)
            if plan is None:
                st.error(f"Could not produce a valid itinerary after {MAX_ATTEMPTS} attempts. "
                         "No itinerary is shown. Try again or change your inputs.")
            else:
                st.session_state["result"] = {"plan": plan, "cand": cand, "dates": dates, "city": city,
                                              "budget": budget, "n_days": n_days}

    if "result" in st.session_state:
        render_result(st.session_state["result"], client)


try:
    main()
finally:
    # Runs even after st.stop(), so the note is always at the bottom.
    st.divider()
    st.caption("Responsible AI note: " + RESPONSIBLE_AI_NOTE)
