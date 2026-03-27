# =========================
# 🔹 OSM FETCH + FORMAT
# =========================
import requests
import pandas as pd

def overpass_to_dataframe(response_json):
    elements = response_json.get("elements", [])

    rows = []
    for item in elements:
        tags = item.get("tags", {})

        rows.append({
            "Place ID (OSM ID)": item.get("id"),
            "lat": item.get("lat"),
            "lon": item.get("lon"),
            "Name": tags.get("name"),
            "Category Tag": next((k for k in ("amenity","shop","tourism","leisure") if k in tags), None),
            "Place Type": next((tags[k] for k in ("amenity","shop","tourism","leisure") if k in tags), None),
            "Address Information": ", ".join(filter(None, (
                tags.get("addr:housenumber"),
                tags.get("addr:street"),
                tags.get("addr:city"),
                tags.get("addr:postcode"),
            ))),
            "Contact Details": " | ".join(filter(None, (
                tags.get("phone"),
                tags.get("website"),
            ))),
            "Operational Info": tags.get("opening_hours"),
            "Metadata": f"{item.get('timestamp','')} | {tags.get('source','')}".strip(" |")
        })

    return pd.DataFrame(rows)

def load_baseline_osm():
    url = "https://overpass.kumi.systems/api/interpreter"
    query = """
    [out:json][timeout:180];
    area["name"="Singapore"]["boundary"="administrative"]->.searchArea;
    (
      nwr["amenity"="restaurant"](area.searchArea);
      nwr["amenity"="cafe"](area.searchArea);
      nwr["tourism"="attraction"](area.searchArea);
      nwr["tourism"="hotel"](area.searchArea);
      nwr["leisure"="amusement_park"](area.searchArea);
      nwr["shop"="mall"](area.searchArea);
      nwr["shop"="department_store"](area.searchArea);
      nwr["shop"="supermarket"](area.searchArea);
      nwr["amenity"="pharmacy"](area.searchArea);
      nwr["amenity"="fuel"](area.searchArea);
    );
    out center qt;
    """

    print("Fetching OSM baseline...")
    r = requests.post(url, data={'data': query}, timeout=180)
    r.raise_for_status()
    return overpass_to_dataframe(r.json())
OSM_DF = load_baseline_osm()
OSM_DF.to_csv("osm_baseline.csv", index=False)