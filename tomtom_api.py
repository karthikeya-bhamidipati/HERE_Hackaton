import os
import requests
import urllib.parse
import time
import json
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

def fetch_tomtom_data(api_key, categories, country_code="SG", limit=1000):
    """
    Fetches POI data from TomTom API for specified categories with pagination.
    Uses a radial search across multiple geographic points to maximize results.
    """
    # Using the POI Search endpoint
    base_url = "https://api.tomtom.com/search/2/poiSearch"
    
    # Define a grid of search points to cover Singapore optimally
    # Radius is set to 12000 meters (12km) to ensure overlapping coverage
    search_points = [
        {"name": "Central", "lat": 1.3521, "lon": 103.8198, "radius": 12000},
        {"name": "West",    "lat": 1.3321, "lon": 103.7469, "radius": 12000},
        {"name": "East",    "lat": 1.3521, "lon": 103.9398, "radius": 12000},
        {"name": "North",   "lat": 1.4321, "lon": 103.8198, "radius": 12000},
        {"name": "South",   "lat": 1.2821, "lon": 103.8198, "radius": 12000}
    ]
    
    results_by_category = {}
    
    for category in categories:
        print(f"\n[DEBUG] {'='*50}")
        print(f"[DEBUG] Starting broad sweep for category: '{category}'")
        
        # URL encode the category for the API request
        encoded_query = urllib.parse.quote(category)
        url = f"{base_url}/{encoded_query}.json"
        
        # Dictionary to store unique POIs by their ID to prevent duplicates from overlapping circles
        unique_pois = {}
        
        for point in search_points:
            print(f"[DEBUG] --- Searching around {point['name']} (Lat: {point['lat']}, Lon: {point['lon']}) ---")
            offset = 0
            
            # TomTom max limit per request is 100
            while offset < limit:
                # Calculate how many we still need for this batch
                current_limit = min(100, limit - offset)
                
                # Query parameters for a radial search within Singapore
                params = {
                    'key': api_key,
                    'countrySet': country_code,
                    'lat': point["lat"],
                    'lon': point["lon"],
                    'radius': point["radius"],
                    'limit': current_limit,
                    'ofs': offset
                }
                
                print(f"[DEBUG]   Fetching offset {offset} to {offset + current_limit - 1}...")
                
                try:
                    response = requests.get(url, params=params)
                    
                    if response.status_code == 200:
                        data = response.json()
                        results = data.get('results', [])
                        
                        if not results:
                            print(f"[DEBUG]   No more results available for '{category}' here.")
                            break
                            
                        # Add results to our unique dictionary
                        new_items = 0
                        for r in results:
                            poi_id = r.get("id")
                            if poi_id and poi_id not in unique_pois:
                                unique_pois[poi_id] = r
                                new_items += 1
                                
                        print(f"[DEBUG]   Fetched {len(results)} items. Added {new_items} new unique POIs.")
                        
                        # If we received fewer results than requested, we've hit the end of all available data
                        if len(results) < current_limit:
                            print(f"[DEBUG]   Reached the end of available API results for this point.")
                            break
                            
                        offset += current_limit
                    else:
                        print(f"[DEBUG]   Error Status Code: {response.status_code}")
                        print(f"[DEBUG]   Error Details: {response.text}")
                        break
                        
                except requests.exceptions.RequestException as e:
                    print(f"[DEBUG]   HTTP Request Exception: {str(e)}")
                    break
                except Exception as e:
                    print(f"[DEBUG]   Unexpected Exception: {str(e)}")
                    break
                    
                # Sleep slightly to avoid hitting API rate limits
                time.sleep(0.5)
                
        print(f"[DEBUG] Total unique results accumulated for '{category}': {len(unique_pois)}")
        results_by_category[category] = list(unique_pois.values())
        
    return results_by_category

if __name__ == "__main__":
    # Replace with your actual TomTom API key or set it in your environment
    API_KEY = os.environ.get("TOMTOM_API_KEY", "").strip()

    CATEGORIES = [
        "restaurants", 
        "cafes", 
        "tourist attractions", 
        "hotels", 
        "amusement parks", 
        "shopping malls", 
        "department stores", 
        "grocery stores", 
        "pharmacies", 
        "fuel stations"
    ]
    
    print("[DEBUG] ==================================================")
    print("[DEBUG] Starting TomTom API data fetch script")
    print("[DEBUG] ==================================================")
    print(f"[DEBUG] Target Country: Singapore (SG)")
    print(f"[DEBUG] Total Categories to search: {len(CATEGORIES)}")
    
    all_data = fetch_tomtom_data(api_key=API_KEY, categories=CATEGORIES, country_code="SG", limit=1000)
    
    print(f"[DEBUG] ==================================================")
    print(f"[DEBUG] Formatting data to DataFrame and exporting to CSV...")
    
    data = []
    # Loop over the organized JSON to extract exactly what we need
    for category, items in all_data.items():
        for result in items:
            record = {
                "id": result.get("id"),
                "name": result.get("poi", {}).get("name"),
                "category": category,
                "address": result.get("address", {}).get("freeformAddress"),
                "lat": result.get("position", {}).get("lat"),
                "lon": result.get("position", {}).get("lon")
            }
            data.append(record)
            
    df = pd.DataFrame(data)
    csv_filename = "tomtom_data.csv"
    df.to_csv(csv_filename, index=False)
    print(f"[DEBUG] Successfully exported {len(df)} flattened records to {csv_filename}")
        
    print("[DEBUG] Script completed.")
