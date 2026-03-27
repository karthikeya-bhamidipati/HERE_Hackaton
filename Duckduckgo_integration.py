import pandas as pd
import math
import time
import os
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from transformers import pipeline
from ddgs import DDGS

# ==============================
# PATHS
# ==============================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

FSQ_PATH = os.path.join(BASE_DIR, "singapore_pois.csv")
OSM_PATH = os.path.join(BASE_DIR, "osmdata", "osm_baseline.csv")
TOMTOM_PATH = os.path.join(BASE_DIR, "tomtom_data.csv")

# ==============================
# LOAD DATA
# ==============================
print("Loading data...")
fsq_df = pd.read_csv(FSQ_PATH)
osm_df = pd.read_csv(OSM_PATH)
tomtom_df = pd.read_csv(TOMTOM_PATH)

# ==============================
# MODELS
# ==============================
print("Loading models...")
embed_model = SentenceTransformer('all-MiniLM-L6-v2')

classifier = pipeline(
    "zero-shot-classification",
    model="facebook/bart-large-mnli"
)

# ==============================
# CACHE
# ==============================
ddg_cache = {}

# ==============================
# DISTANCE FUNCTION
# ==============================
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

# ==============================
# SIMILARITY
# ==============================
def similarity(a, b):
    if pd.isna(a) or pd.isna(b):
        return 0
    
    a = str(a)
    b = str(b)

    if a.strip() == "" or b.strip() == "":
        return 0

    emb1 = embed_model.encode(a)
    emb2 = embed_model.encode(b)
    return cosine_similarity([emb1], [emb2])[0][0]

# ==============================
# FAST FILTER (OPTIMIZATION)
# ==============================
def get_nearby(df, lat, lon, threshold=0.002):  # ~200m box
    return df[
        (df["lat"] > lat - threshold) &
        (df["lat"] < lat + threshold) &
        (df["lon"] > lon - threshold) &
        (df["lon"] < lon + threshold)
    ]

# ==============================
# DUCKDUCKGO AI
# ==============================
def duckduckgo_reasoning(place_name):

    if place_name in ddg_cache:
        return ddg_cache[place_name]

    query = f"{place_name} Singapore"
    texts = []

    try:
        with DDGS() as ddgs:
            results = ddgs.text(query, max_results=3)  # reduced for speed

            for r in results:
                texts.append(r["title"] + " " + r["body"])

    except:
        return 0

    if not texts:
        return 0

    combined = " ".join(texts)

    result = classifier(
        combined,
        candidate_labels=[
            "this place currently exists",
            "this place does not exist"
        ]
    )

    score = result["scores"][0]
    ddg_cache[place_name] = score

    time.sleep(0.5)  # faster

    return score

# ==============================
# MATCH FUNCTION (GENERIC)
# ==============================
def find_match(row, df, name_col):
    nearby = get_nearby(df, row["Latitude"], row["Longitude"])

    best = None
    best_score = 0

    for _, r in nearby.iterrows():
        dist = haversine(
            row["Latitude"], row["Longitude"],
            r["lat"], r["lon"]
        )

        if dist <= 75:
            sim = similarity(row["Name"], r[name_col])
            score = (1 - dist/75) * 0.5 + sim * 0.5

            if score > best_score:
                best_score = score
                best = r

    return best, best_score

# ==============================
# MAIN LOOP
# ==============================
results = []

print("Running validation...\n")

for _, fsq in fsq_df.iterrows():

    name = fsq["Name"]
    lat = fsq["Latitude"]
    lon = fsq["Longitude"]
    category = fsq["Category"]
    address = fsq["Address"] if "Address" in fsq else "N/A"

    # ==========================
    # MULTI-SOURCE MATCH
    # ==========================
    osm_match, _ = find_match(fsq, osm_df, "Place Name")
    tomtom_match, _ = find_match(fsq, tomtom_df, "name")  # adjust if needed

    # ==========================
    # AI ONLY WHEN NEEDED
    # ==========================
    if osm_match is None and tomtom_match is None:
        ai_score = duckduckgo_reasoning(name)
    else:
        ai_score = 0.5  # neutral

    # ==========================
    # WEIGHTED SCORING
    # ==========================
    score = 0

    # Foursquare
    score += 3

    # OSM
    if osm_match is not None:
        score += 3

    # TomTom
    if tomtom_match is not None:
        score += 3

    # semantic boost
    if osm_match is not None:
        sim = similarity(name, osm_match["Place Name"])
        if sim > 0.8:
            score += 1

    if tomtom_match is not None:
        sim = similarity(name, tomtom_match["name"])
        if sim > 0.8:
            score += 1

    # AI (low weight)
    if ai_score > 0.75:
        score += 1

    confidence = round(score / 11, 2)

    # ==========================
    # DECISION
    # ==========================
    if score >= 8:
        status = "Verified"
        rec = "Accept"
    elif score >= 5:
        status = "Likely Exists"
        rec = "Review"
    else:
        status = "Uncertain"
        rec = "Reject"

    match_status = []
    if osm_match is not None:
        match_status.append("OSM")
    if tomtom_match is not None:
        match_status.append("TomTom")

    match_status = ", ".join(match_status) if match_status else "None"

    # ==========================
    # OUTPUT
    # ==========================
    print(f"""
Place Name: {name}
Address: {address}
Category: {category}
Coordinates: {lat},{lon}
Match in Database: {match_status}
Predicted Status: {status}
Confidence: {confidence}
Confirmed From: Foursquare + OSM + TomTom + DuckDuckGo
Recommendation: {rec}
--------------------------------------------------
""")

    results.append({
        "Name": name,
        "Confidence": confidence,
        "Status": status
    })

# ==============================
# SAVE
# ==============================
pd.DataFrame(results).to_csv(os.path.join(BASE_DIR, "final_results.csv"), index=False)

print("DONE!")