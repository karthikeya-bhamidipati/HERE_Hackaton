import pandas as pd
import numpy as np
import math
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import BallTree

# ==============================
# LOAD DATA
# ==============================
print("Loading data...")
fsq_df = pd.read_csv("foursquare_data.csv").dropna(subset=['Latitude', 'Longitude'])
fsq_df["Source"] = "Foursquare"

tt_df = pd.read_csv("tomtom_data.csv")
if "name" in tt_df.columns:
    tt_df = tt_df.rename(columns={"name": "Name", "lat": "Latitude", "lon": "Longitude", "category": "Category", "address": "Address"})
tt_df = tt_df.dropna(subset=['Latitude', 'Longitude'])
tt_df["Source"] = "TomTom"

osm_df = pd.read_csv("osm_baseline.csv").dropna(subset=['lat', 'lon'])

# ==============================
# BATCHED NLP EMBEDDINGS
# ==============================
print("Loading NLP model computing embeddings (This will only take a moment)...")
model = SentenceTransformer('all-MiniLM-L6-v2')

# Explicitly cast to string to prevent any NaN float errors creeping into the Transformer
all_names = set(
    [str(x) for x in fsq_df["Name"].tolist()] + 
    [str(x) for x in tt_df["Name"].tolist()] + 
    [str(x) for x in osm_df["Place Name"].tolist()]
)
all_names_list = list(all_names)

embeddings_matrix = model.encode(all_names_list, show_progress_bar=True)
embeddings_dict = {name: emb for name, emb in zip(all_names_list, embeddings_matrix)}

def get_similarity(name1, name2):
    emb1 = embeddings_dict[str(name1)]
    emb2 = embeddings_dict[str(name2)]
    return cosine_similarity([emb1], [emb2])[0][0]

# ==============================
# DISTANCE & SPATIAL INDEXING
# ==============================
EARTH_RADIUS = 6371000  # meters
RADIUS_250M = 250 / EARTH_RADIUS  # radius threshold in radians

def haversine(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * EARTH_RADIUS * math.atan2(math.sqrt(a), math.sqrt(1 - a))

fsq_df['lat_rad'] = np.radians(fsq_df['Latitude'])
fsq_df['lon_rad'] = np.radians(fsq_df['Longitude'])

tt_df['lat_rad'] = np.radians(tt_df['Latitude'])
tt_df['lon_rad'] = np.radians(tt_df['Longitude'])

osm_df['lat_rad'] = np.radians(osm_df['lat'])
osm_df['lon_rad'] = np.radians(osm_df['lon'])

# ==============================
# DEDUPLICATE FSQ & TOMTOM
# ==============================
print("Deduplicating Foursquare and TomTom datasets using BallTree...")
fsq_tree = BallTree(fsq_df[['lat_rad', 'lon_rad']], metric='haversine')

fsq_records = fsq_df.to_dict("records")
tt_records = tt_df.to_dict("records")

tt_points = tt_df[['lat_rad', 'lon_rad']].values
indices_within_250m = fsq_tree.query_radius(tt_points, r=RADIUS_250M)

combined_records = []
fsq_matched_indices = set()

for i, tt_row in enumerate(tt_records):
    candidate_fsq_indices = indices_within_250m[i]
    
    best_match_idx = -1
    best_score = 0
    
    for j in candidate_fsq_indices:
        if j in fsq_matched_indices:
            continue
            
        fsq_row = fsq_records[j]
        
        dist = haversine(
            tt_row["Latitude"], tt_row["Longitude"],
            fsq_row["Latitude"], fsq_row["Longitude"]
        )
        
        sim = get_similarity(tt_row["Name"], fsq_row["Name"])
        combined_score = (1 - dist/250) * 0.5 + sim * 0.5
        
        if combined_score > best_score:
            best_score = combined_score
            best_match_idx = j
                
    if best_match_idx != -1 and best_score >= 0.55:
        fsq_matched_indices.add(best_match_idx)
        merged_record = fsq_records[best_match_idx].copy()
        merged_record["Source"] = "tom tom, foursquare"
        combined_records.append(merged_record)
    else:
        combined_records.append(tt_row)

for j, fsq_row in enumerate(fsq_records):
    if j not in fsq_matched_indices:
        combined_records.append(fsq_row)

combined_df = pd.DataFrame(combined_records)
print(f"Combined dataset size: {len(combined_df)} records.")

combined_df['lat_rad'] = np.radians(combined_df['Latitude'])
combined_df['lon_rad'] = np.radians(combined_df['Longitude'])

# ==============================
# FIND BEST OSM MATCH
# ==============================
print("Comparing against OSM baseline using BallTree...")
osm_tree = BallTree(osm_df[['lat_rad', 'lon_rad']], metric='haversine')
osm_records = osm_df.to_dict("records")

combined_points = combined_df[['lat_rad', 'lon_rad']].values
indices_within_osm_250m = osm_tree.query_radius(combined_points, r=RADIUS_250M)

def find_best_match_fast(combined_row, candidate_osm_indices):
    best_match = None
    best_score = 0
    best_idx = -1
    best_sim = 0
    best_dist = 250

    for idx in candidate_osm_indices:
        osm_row = osm_records[idx]
        
        dist = haversine(
            combined_row["Latitude"], combined_row["Longitude"],
            osm_row["lat"], osm_row["lon"]
        )

        sim = get_similarity(combined_row["Name"], osm_row["Place Name"])
        combined_score = (1 - dist/250) * 0.5 + sim * 0.5

        if combined_score > best_score:
            best_score = combined_score
            best_match = osm_row
            best_idx = idx
            best_sim = sim
            best_dist = dist

    return best_match, best_score, best_idx, best_sim, best_dist

# ==============================
# MAIN LOOP AGAINST OSM
# ==============================
results = []
combined_records_dict = combined_df.to_dict("records")
matched_osm_indices = set()

for i, row in enumerate(combined_records_dict):
    name = row["Name"]
    lat = row["Latitude"]
    lon = row["Longitude"]
    category = row["Category"]
    address = row.get("Address", "N/A")
    source = row["Source"]

    candidate_osm_indices = indices_within_osm_250m[i]
    match, score, best_idx, sim, dist = find_best_match_fast(row, candidate_osm_indices)

    if match is not None and score >= 0.40:
        # Complex categorization based on strict distances and NLP string matching
        if dist <= 50 and sim >= 0.7:
            predicted_status = "Confirmed Exists"
            recommendation = "Accept"
        elif dist <= 100 and sim >= 0.5:
            predicted_status = "Likely Exists"
            recommendation = "Accept"
        elif dist <= 250 and sim >= 0.8:
            predicted_status = "Location Shift"
            recommendation = "Review"
        elif dist <= 50 and sim < 0.4:
            predicted_status = "Name Mismatch"
            recommendation = "Review"
        else:
            predicted_status = "Exists (Low Confidence)"
            recommendation = "Review"
        
        confidence = round(score, 2)
        match_status = "Found"
        
        # Reward confidence if confirmed by multiple sources
        if source == "tom tom, foursquare":
            confidence = min(confidence + 0.15, 0.99)
            
        matched_osm_indices.add(best_idx)
    else:
        predicted_status = "New Place"
        match_status = "Not Found wrt OSM"
        recommendation = "Review"
        
        if source == "tom tom, foursquare":
            confidence = 0.85
        else:
            confidence = 0.60

    results.append({
        "Name": name,
        "Lat": lat,
        "Lon": lon,
        "Address": address,
        "Category": category,
        "Match in Database": match_status,
        "Status": predicted_status,
        "Confidence": confidence,
        "Confirmed From": source,
        "Recommendation": recommendation
    })

# Add unverified OSM places as 'Closed'
print("Appending unmatched OSM places as 'Closed'...")
for idx, osm_row in enumerate(osm_records):
    if idx not in matched_osm_indices:
        results.append({
            "Name": osm_row.get("Place Name", "Unknown"),
            "Lat": osm_row.get("lat"),
            "Lon": osm_row.get("lon"),
            "Address": osm_row.get("Address Information", "N/A"),
            "Category": osm_row.get("Category Tag", "N/A"),
            "Match in Database": "Not Found in Foursquare/TomTom",
            "Status": "Maybe Closed",
            "Confidence": 0.45,
            "Confirmed From": "tom tom, foursquare",
            "Recommendation": "Review"
        })

# ==============================
# SAVE SUMMARY
# ==============================
pd.DataFrame(results).to_csv("comparison_results.csv", index=False)

print("✅ Done!")