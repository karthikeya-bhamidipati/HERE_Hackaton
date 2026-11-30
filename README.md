# AI-Driven POI Change Detection & Geospatial Verification System

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Hackathon](https://img.shields.io/badge/Event-HERE%20Technologies%20Hackathon%202026-orange.svg)]()
[![Region](https://img.shields.io/badge/Study%20Area-Singapore-crimson.svg)]()
[![License](https://img.shields.io/badge/License-MIT-green.svg)]()

An end-to-end multi-source geospatial intelligence pipeline developed for the **HERE Technologies Geospatial Hackathon 2026**. The platform automates Point-of-Interest (POI) change detection, attribute reconciliation, and spatial anomaly detection across the Singapore metropolitan area by harmonizing OpenStreetMap (OSM) baseline data with commercial API providers (TomTom, Foursquare) and web-scale contextual validation (DuckDuckGo).

---

## 1. Problem Formulation & Architecture

Rapid urban development in high-density metropolitan regions like Singapore causes continuous churn in commercial Points of Interest (openings, closures, rebrandings, coordinate drift). Manual field auditing cannot scale to keep navigational maps fresh.

This project delivers an automated spatial matching and entity resolution framework:

```
  +-------------------------------------------------------------+
  |              MULTI-SOURCE DATA INGESTION ENGINE             |
  +-------------------------------------------------------------+
         │                              │                 │
         ▼                              ▼                 ▼
  [ OpenStreetMap ]            [ TomTom Places API ]  [ Foursquare API ]
  (Baseline Geometry)          (Commercial POIs)      (Crowdsourced Venues)
         │                              │                 │
         +------------------------------+-----------------+
                                        │
                                        ▼
  +-------------------------------------------------------------+
  |             SPATIAL INDEXING & ENTITY RESOLUTION            |
  |  - Spatial KD-Tree Indexing (Haversine Distance Filter)     |
  |  - Fuzzy String Similarity (Levenshtein / Jaro-Winkler)     |
  |  - Category Alignment & Semantic Normalization              |
  |  - AI-Scored Confidence Weighting                           |
  +-------------------------------------------------------------+
                                        │
                                        ▼
  +-------------------------------------------------------------+
  |                   WEB CONTEXT ENRICHMENT                    |
  |  - DuckDuckGo Search API for closure & operating status     |
  +-------------------------------------------------------------+
                                        │
                                        ▼
  +-------------------------------------------------------------+
  |                     CHANGE CLASSIFICATION                   |
  |  [VERIFIED]  |  [NEW POI]  |  [CLOSED / MOVED]  | [MODIFIED]|
  +-------------------------------------------------------------+
                                        │
                                        ▼
  +-------------------------------------------------------------+
  |                   DELIVERY & VISUALIZATION                  |
  |  - Interactive Folium/Leaflet Web Map (`output_map.html`)   |
  |  - Standard GeoJSON Spatial Export (`output.geojson`)       |
  |  - Tabular Audit Report (`comparison_results.csv`)          |
  +-------------------------------------------------------------+
```

---

## 2. Methodology & Key Modules

| Script | Purpose & Functionality |
|---|---|
| **`osm_api.py`** | Extracts and normalizes the ground-truth baseline of Singapore POIs via Overpass API into `osm_baseline.csv`. |
| **`tomtom_api.py`** | Queries the TomTom Search & Places API for commercial venue data, storing responses in `tomtom_data.csv`. |
| **`foursquare_api.py`** | Harvests venue categories, addresses, and geographic coordinates from the Foursquare Places API (`foursquare_data.csv`). |
| **`spatial_matching.py`** | Core entity resolution engine. Computes geographic proximity matrices via Haversine distance, applies fuzzy token matching on venue names, and assigns composite match confidence scores. |
| **`Duckduckgo_integration.py`** | Queries real-time web search snippets to verify whether unconfirmed or anomalous venues have permanently closed or relocated. |
| **`visuvalization.py`** | Synthesizes classification results into an interactive, multi-layer Leaflet map (`output_map.html`) with clustered markers color-coded by change status. |

---

## 3. Results & Primary Deliverables

- **`output_map.html`:** Full-screen interactive map showcasing thousands of analyzed Singapore POIs categorized by status (Existing/Verified, New Discovery, Potential Closure, Coordinate Drift).
- **`output.geojson`:** Machine-readable spatial dataset ready for direct ingestion into QGIS, ArcGIS, or routing engines.
- **`AI-Driven POI Change Detection System.pdf`:** Complete submission presentation deck covering architectural design, benchmark metrics, and production roadmap.
- **`Problem Statement.pdf`:** Official hackathon challenge guidelines and evaluation criteria.

---

## 4. Quickstart & Usage

### Prerequisites
```bash
git clone https://github.com/karthikeya-bhamidipati/here-geospatial-hackathon-2026.git
cd here-geospatial-hackathon-2026
pip install requests pandas numpy folium geopy scikit-learn
```

### Configuration
Copy the template and supply your developer keys:
```bash
cp .env.example .env
```
```ini
TOMTOM_API_KEY=your_tomtom_key
FOURSQUARE_API_KEY=your_foursquare_key
HERE_API_KEY=your_here_key
```

### Pipeline Execution
```bash
# 1. Harvest multi-source data
python osm_api.py
python tomtom_api.py
python foursquare_api.py

# 2. Run spatial matching & anomaly detection
python spatial_matching.py

# 3. Perform web verification
python Duckduckgo_integration.py

# 4. Generate interactive visual map
python visuvalization.py
```

Open `output_map.html` in any modern web browser to explore the interactive visual change detection dashboard.

---

## 5. License

Released under the MIT License. Developed for the HERE Technologies India Hackathon 2026.
