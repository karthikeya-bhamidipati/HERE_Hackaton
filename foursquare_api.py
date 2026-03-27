import os
import requests
import csv
import time
import random
from dotenv import load_dotenv

load_dotenv()

# ==============================
# API CONFIG
# ==============================
api_key = os.environ.get("FOURSQUARE_API_KEY", "").strip()

url = "https://places-api.foursquare.com/places/search"

headers = {
    "accept": "application/json",
    "Authorization": f"Bearer {api_key}",
    "X-Places-Api-Version": "2025-06-17"
}

# ==============================
# GRID SETTINGS
# ==============================
LAT_START, LAT_END = 1.24, 1.45
LON_START, LON_END = 103.60, 104.00

STEP = 0.01
MAX_CALLS = 900
RADIUS = 3000

# ==============================
# CATEGORY IDS (WITH SUBCATEGORIES)
# ==============================
CATEGORY_IDS = [
    "4d4b7105d754a06374d81259",
    "4bf58dd8d48988d1e0931735",
    "4bf58dd8d48988d16d941735",
    "4bf58dd8d48988d1fa931735",
    "5109983191d435c0d71c2bb1",
    "4bf58dd8d48988d181941735",
    "4bf58dd8d48988d182941735",
    "4bf58dd8d48988d193941735",
    "4bf58dd8d48988d17b941735",
    "4bf58dd8d48988d1fd941735",
    "4bf58dd8d48988d1f6941735",
    "4bf58dd8d48988d118951735",
    "4bf58dd8d48988d10f951735",
    "4bf58dd8d48988d113951735"
]

FIELDS = "fsq_place_id,name,latitude,longitude,location,categories"

# ==============================
# CLASSIFIER
# ==============================
def classify_place(cat_names):
    text = " ".join(cat_names).lower()

    if "restaurant" in text:
        return "Restaurant"
    elif "cafe" in text or "coffee" in text:
        return "Cafe"
    elif "hotel" in text:
        return "Hotel"
    elif "park" in text:
        return "Amusement Park"
    elif "mall" in text:
        return "Shopping Mall"
    elif "department store" in text:
        return "Department Store"
    elif "grocery" in text or "supermarket" in text:
        return "Grocery Store"
    elif "pharmacy" in text:
        return "Pharmacy"
    elif "gas" in text or "fuel" in text:
        return "Fuel Station"
    elif "museum" in text or "attraction" in text:
        return "Tourist Attraction"
    else:
        return None

# ==============================
# FILES
# ==============================
output_file = "foursquare_data.csv"
visited_cells_file = "visited_cells.csv"

# ==============================
# LOAD VISITED CELLS
# ==============================
visited_cells = set()

try:
    with open(visited_cells_file, "r") as f:
        for line in f:
            lat, lon = line.strip().split(",")
            visited_cells.add((float(lat), float(lon)))

    print(f"🔁 Loaded {len(visited_cells)} visited cells")

except FileNotFoundError:
    print("🆕 No visited cells yet")

# ==============================
# DATA STORAGE
# ==============================
all_data = []
seen_ids = set()
call_count = 0

print("🚀 Starting fresh data collection...")

lat = LAT_START
while lat <= LAT_END:
    lon = LON_START

    while lon <= LON_END:
        if call_count >= MAX_CALLS:
            print("⚠️ Max API calls reached.")
            break

        cell_key = (round(lat, 4), round(lon, 4))

        # ✅ SKIP already visited grid cells
        if cell_key in visited_cells:
            lon += STEP
            continue

        # random offset
        lat_offset = lat + random.uniform(-0.003, 0.003)
        lon_offset = lon + random.uniform(-0.003, 0.003)

        params = {
            "ll": f"{lat_offset},{lon_offset}",
            "radius": RADIUS,
            "limit": 50,
            "fields": FIELDS,
            "categories": ",".join(CATEGORY_IDS)
        }

        try:
            response = requests.get(url, params=params, headers=headers, timeout=10)

            if response.status_code == 200:
                results = response.json().get("results", [])

                print(f"📡 Got {len(results)} results")

                for place in results:
                    f_id = place.get("fsq_place_id")

                    if not f_id or f_id in seen_ids:
                        continue

                    seen_ids.add(f_id)

                    name = place.get("name")
                    latitude = place.get("latitude")
                    longitude = place.get("longitude")
                    address = place.get("location", {}).get("formatted_address", "N/A")

                    cat_names = [c["name"] for c in place.get("categories", [])]
                    category = classify_place(cat_names)

                    if category is None:
                        continue

                    all_data.append([
                        f_id,
                        name,
                        latitude,
                        longitude,
                        category,
                        address
                    ])

                call_count += 1
                print(f"✅ Calls: {call_count} | Places: {len(all_data)}")

                # ✅ mark cell as visited
                visited_cells.add(cell_key)

                with open(visited_cells_file, "a") as f:
                    f.write(f"{cell_key[0]},{cell_key[1]}\n")

                # ✅ save data continuously
                with open(output_file, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["ID", "Name", "Latitude", "Longitude", "Category", "Address"])
                    writer.writerows(all_data)

            else:
                print(f"❌ Error {response.status_code}: {response.text}")

        except Exception as e:
            print(f"⚠️ Request failed: {e}")

        time.sleep(0.25)
        lon += STEP

    if call_count >= MAX_CALLS:
        break

    lat += STEP

print(f"\n🎉 DONE! Saved {len(all_data)} places")