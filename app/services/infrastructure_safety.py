import json
import time
from pathlib import Path
from math import radians, sin, cos, sqrt, atan2

# ==========================================================
# DYUTA - LOCAL INFRASTRUCTURE-BASED ROUTE SAFETY
# Uses locally extracted OpenStreetMap infrastructure data.
# No Overpass API requests are required.
# ==========================================================

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "infrastructure_points.json"

MAX_DISTANCE_KM = 1.0

FACILITY_CATEGORIES = (
    "police_station",
    "hospital",
    "fire_station",
    "ambulance_station",
    "clinic",
    "pharmacy",
    "mapped_shop",
    "mapped_public_place",
)

_facilities_cache = None
_facilities_cache_lock = None


def load_local_infrastructure():
    """Load locally extracted OSM facilities once and reuse them."""

    global _facilities_cache

    if _facilities_cache is not None:
        return _facilities_cache

    if not DATA_FILE.exists():
        print(f"[DYUTA OSM] Local dataset not found: {DATA_FILE}")
        return None

    try:
        print(f"[DYUTA OSM] Loading local dataset: {DATA_FILE}")

        started = time.perf_counter()

        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            print("[DYUTA OSM] Invalid local dataset format.")
            return None

        valid_facilities = []

        for item in data:
            if not isinstance(item, dict):
                continue

            try:
                latitude = float(item["latitude"])
                longitude = float(item["longitude"])
                category = item["category"]

                if category not in FACILITY_CATEGORIES:
                    continue

                if not (-90 <= latitude <= 90):
                    continue

                if not (-180 <= longitude <= 180):
                    continue

                valid_facilities.append(
                    {
                        "osm_id": item.get("id", item.get("osm_id")),
                        "name": item.get("name") or "Unnamed mapped location",
                        "category": category,
                        "latitude": latitude,
                        "longitude": longitude,
                        "opening_hours": item.get("opening_hours"),
                        "source": "OpenStreetMap",
                    }
                )

            except (KeyError, TypeError, ValueError):
                continue

        _facilities_cache = valid_facilities

        print(
            f"[DYUTA OSM] Loaded {len(valid_facilities)} facilities "
            f"in {time.perf_counter() - started:.3f} seconds"
        )

        return _facilities_cache

    except (OSError, json.JSONDecodeError) as exc:
        print(f"[DYUTA OSM] Dataset loading failed: {exc}")
        return None


def haversine_distance_km(lat1, lon1, lat2, lon2):
    """Calculate distance between two geographic coordinates."""

    earth_radius_km = 6371.0

    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2

    return earth_radius_km * 2 * atan2(sqrt(a), sqrt(1 - a))


def distance_to_route_km(route_points, facility_lat, facility_lon):
    """
    Calculate minimum approximate distance from a facility
    to any segment of the route.
    """

    if not route_points:
        return None

    minimum_distance = float("inf")

    for index in range(len(route_points) - 1):
        lat1, lon1 = route_points[index]
        lat2, lon2 = route_points[index + 1]

        mean_lat = radians((lat1 + lat2 + facility_lat) / 3)

        # Local coordinate projection in kilometres.
        x_scale = 111.32 * cos(mean_lat)
        y_scale = 110.574

        ax = lon1 * x_scale
        ay = lat1 * y_scale

        bx = lon2 * x_scale
        by = lat2 * y_scale

        px = facility_lon * x_scale
        py = facility_lat * y_scale

        dx = bx - ax
        dy = by - ay

        segment_length_squared = dx * dx + dy * dy

        if segment_length_squared == 0:
            distance = sqrt((px - ax) ** 2 + (py - ay) ** 2)
        else:
            projection = ((px - ax) * dx + (py - ay) * dy) / segment_length_squared

            projection = max(0.0, min(1.0, projection))

            closest_x = ax + projection * dx
            closest_y = ay + projection * dy

            distance = sqrt((px - closest_x) ** 2 + (py - closest_y) ** 2)

        minimum_distance = min(minimum_distance, distance)

    if len(route_points) == 1:
        lat, lon = route_points[0]
        minimum_distance = haversine_distance_km(lat, lon, facility_lat, facility_lon)

    return minimum_distance


def unavailable_result(reason):
    return {
        "available": False,
        "coverage": "unavailable",
        "facilities": [],
        "facility_counts": {category: 0 for category in FACILITY_CATEGORIES},
        "summary": "Local infrastructure data could not be loaded.",
        "limitations": [
            reason,
            "Missing infrastructure data must not be interpreted as evidence that a route is safe.",
        ],
        "stale": False,
        "data_age_seconds": None,
    }


async def assess_route_infrastructure(route_points):
    """
    Find locally mapped infrastructure within 1 km of a route.
    Does not make network requests.
    """

    started = time.perf_counter()

    if not route_points or len(route_points) < 2:
        return unavailable_result(
            "Insufficient route geometry for infrastructure analysis."
        )

    try:
        normalized_points = [
            (float(point[0]), float(point[1])) for point in route_points
        ]

        for latitude, longitude in normalized_points:
            if not (-90 <= latitude <= 90):
                raise ValueError("Latitude outside valid range.")

            if not (-180 <= longitude <= 180):
                raise ValueError("Longitude outside valid range.")

    except (TypeError, ValueError, IndexError):
        return unavailable_result("Invalid route coordinates.")

    facilities = load_local_infrastructure()

    if facilities is None:
        return unavailable_result(
            f"Local infrastructure dataset is missing or invalid: {DATA_FILE}"
        )

    # Bounding-box filtering avoids calculating route distance
    # for facilities far away from the route.
    lat_padding = MAX_DISTANCE_KM / 110.574

    average_latitude = sum(point[0] for point in normalized_points) / len(
        normalized_points
    )

    longitude_scale = max(0.01, cos(radians(average_latitude)))

    lon_padding = MAX_DISTANCE_KM / (111.32 * longitude_scale)

    min_lat = min(p[0] for p in normalized_points) - lat_padding
    max_lat = max(p[0] for p in normalized_points) + lat_padding
    min_lon = min(p[1] for p in normalized_points) - lon_padding
    max_lon = max(p[1] for p in normalized_points) + lon_padding

    relevant = []

    for facility in facilities:
        latitude = facility["latitude"]
        longitude = facility["longitude"]

        if not (min_lat <= latitude <= max_lat and min_lon <= longitude <= max_lon):
            continue

        distance = distance_to_route_km(
            normalized_points,
            latitude,
            longitude,
        )

        if distance is not None and distance <= MAX_DISTANCE_KM:
            relevant.append(
                {
                    **facility,
                    "distance_to_route_km": round(distance, 3),
                }
            )

    relevant.sort(key=lambda item: item["distance_to_route_km"])

    categories = {
        category: [item for item in relevant if item["category"] == category]
        for category in FACILITY_CATEGORIES
    }

    def nearest_distance(category):
        items = categories[category]

        return items[0]["distance_to_route_km"] if items else None

    elapsed = time.perf_counter() - started

    print(f"[DYUTA PERFORMANCE] Local infrastructure lookup: " f"{elapsed:.3f} seconds")

    print(f"[DYUTA OSM] Local facilities near route: " f"{len(relevant)}")

    return {
        "available": True,
        "coverage": "local_dataset",
        "source": "OpenStreetMap",
        "facilities": relevant,
        "facility_counts": {
            category: len(items) for category, items in categories.items()
        },
        "nearest_police_station_km": nearest_distance("police_station"),
        "nearest_hospital_km": nearest_distance("hospital"),
        "nearest_fire_station_km": nearest_distance("fire_station"),
        "nearest_ambulance_station_km": nearest_distance("ambulance_station"),
        "mapped_public_access_points": (
            len(categories["mapped_shop"]) + len(categories["mapped_public_place"])
        ),
        "summary": (
            "Infrastructure locations were retrieved from the local "
            "OpenStreetMap dataset. Distances indicate proximity to "
            "mapped locations, not current availability or operational status."
        ),
        "limitations": [
            "OpenStreetMap coverage may be incomplete or outdated.",
            "The regional extract may include facilities outside Karnataka.",
            "Mapped police stations do not indicate live police patrols.",
            "Mapped hospitals and pharmacies are not confirmed open.",
            "Mapped facilities are not confirmed staffed or operational.",
            "No mapped facility does not prove that none exists.",
        ],
        "stale": False,
        "data_age_seconds": 0,
    }
