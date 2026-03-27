# =========================
# 🔹 MAP + GEOJSON
# =========================
import json
import folium
import pandas as pd

import pandas as pd
import folium
from folium.plugins import MarkerCluster, Fullscreen

def generate_map(df):
    # 1. Critical Performance Fix: Drop rows with missing coordinates
    df = df.dropna(subset=['Lat', 'Lon']).copy()
    
    # Fill NaN names to prevent popup crashes
    df['Name'] = df['Name'].fillna('Unknown')
    
    # 2. Use a lighter Tile set (CartoDB Positron is much faster than OpenStreetMap)
    m = folium.Map(location=[1.29, 103.85], zoom_start=12, tiles='cartodbpositron')
    
    # 3. Create the Cluster (This prevents the freeze)
    marker_cluster = MarkerCluster(
        name="Places",
        overlay=True,
        control=True,
        # Disable clustering at high zoom levels so individual markers pop out
        disableClusteringAtZoom=17 
    ).add_to(m)
    
    color_map = {
        "Confirmed Exists": "darkgreen",
        "Likely Exists": "green",
        "Location Shift": "orange",
        "Name Mismatch": "purple",
        "Exists (Low Confidence)": "cadetblue",
        "New Place": "blue",
        "Closed": "red"
    }
    
    # 4. Efficient Loop
    for _, r in df.iterrows():
        status = str(r["Status"])
        color = color_map.get(status, "lightgray")
        
        # Clean HTML for Popups (escaped quotes to prevent JS errors)
        name_clean = str(r['Name']).replace("'", "\\'")
        popup_html = f"""
        <div style="width:200px; font-family:sans-serif; font-size:12px;">
            <b>{name_clean}</b><br>
            <hr style="margin:5px 0;">
            Status: {status}<br>
            Conf: {r['Confidence']:.2f}<br>
            Rec: {r['Recommendation']}
        </div>
        """
        
        # Add to cluster, NOT to map m
        folium.Marker(
            location=[float(r["Lat"]), float(r["Lon"])],
            popup=folium.Popup(popup_html, max_width=250),
            icon=folium.Icon(color=color, icon='info-sign'),
            tooltip=str(r['Name']) 
        ).add_to(marker_cluster)
        
    # 5. Add Fullscreen and save
    Fullscreen().add_to(m)
    m.save("output_map.html")
    print(f"✅ Success! Map saved with {len(df)} points.")

def export_geojson(df):
    features = []
    for _, r in df.iterrows():
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(r["Lon"]), float(r["Lat"])]
            },
            "properties": r.to_dict()
        })
        
    with open("output.geojson", "w") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, indent=2)
    print("✅ GeoJSON saved to output.geojson")

if __name__ == "__main__":
    print("Loading comparison_results.csv...")
    data = pd.read_csv("comparison_results.csv")
    generate_map(data)
    export_geojson(data)