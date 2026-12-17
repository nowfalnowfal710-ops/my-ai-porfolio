import os, subprocess, sys

if not os.path.exists("data/attractions.csv"):
    os.makedirs("data", exist_ok=True)
    subprocess.run([sys.executable, "generate_data.py"], check=True)
"""Creates data/attractions.csv with synthetic attractions (names are clearly fake)."""
import os
import random

import pandas as pd

random.seed(21)

# city -> (number of rows, allowed types, name stems)
CITIES = {
    "Chennai": (18, ["Temple", "Beach", "Museum", "Park", "Fort", "Market"],
                ["Marina", "Kapali", "Adyar", "Guindy", "Mylar", "Elliot", "Besant", "Triplo", "Egmore"]),
    "Mumbai": (18, ["Temple", "Beach", "Museum", "Park", "Fort", "Market"],
               ["Colaba", "Juhu", "Bandra", "Worli", "Dadar", "Girgaon", "Powai", "Versa", "Marine"]),
    "Jaipur": (18, ["Temple", "Museum", "Park", "Fort", "Market"],
               ["Amber", "Nahar", "Pink", "Gaitor", "Sanga", "Jawahar", "Rambagh", "Hawa", "Johri"]),
    "Goa": (17, ["Temple", "Beach", "Museum", "Park", "Fort", "Market"],
            ["Calan", "Baga", "Aguada", "Panjim", "Anjuna", "Mapusa", "Palolem", "Colva", "Old Goa"]),
    "Delhi": (16, ["Temple", "Museum", "Park", "Fort", "Market"],
              ["Lodhi", "Chandni", "Karol", "Mehrauli", "Hauz", "Rajpath", "Nizam", "Purana", "Dilli"]),
}
FEES = {"Temple": [0, 0, 20, 50], "Beach": [0, 0, 0, 10], "Museum": [50, 100, 150, 250],
        "Park": [0, 10, 30, 50], "Fort": [100, 200, 300, 500], "Market": [0, 0, 0]}
HOURS = {"Temple": [0.5, 1, 1.5, 2], "Beach": [1, 2, 3, 4], "Museum": [1.5, 2, 2.5, 3],
         "Park": [1, 1.5, 2, 3], "Fort": [2, 2.5, 3, 4], "Market": [0.5, 1, 1.5, 2]}
OPEN = ["Daily", "Tue-Sun", "Mon,Wed,Fri", "Sat-Thu", "Daily", "Tue-Sun"]
WORD = {"Market": "Bazaar"}

rows, n = [], 1


def add(city, kind, stem, open_days):
    global n
    rows.append({
        "place_id": f"A{n:04d}", "city": city, "attraction": f"Sample {stem} {WORD.get(kind, kind)}",
        "type": kind, "entry_fee": random.choice(FEES[kind]), "visit_hours": random.choice(HOURS[kind]),
        "open_days": open_days,
    })
    n += 1


for city, (count, types, stems) in CITIES.items():
    for i in range(count):
        kind = types[i % len(types)]
        # Museums and forts mostly closed on Monday; markets and beaches often daily.
        open_days = "Tue-Sun" if kind == "Museum" and random.random() < 0.7 else random.choice(OPEN)
        add(city, kind, stems[i % len(stems)], open_days)

# Edge-test city: only 3 attractions, all one type (Beach).
for stem in ["Fort Kochi", "Cherai", "Kappad"]:
    add("Kochi", "Beach", stem, "Daily")

os.makedirs("data", exist_ok=True)
df = pd.DataFrame(rows)
df.to_csv(os.path.join("data", "attractions.csv"), index=False)
print(f"Wrote data/attractions.csv with {len(df)} rows, {df['city'].nunique()} cities.")
