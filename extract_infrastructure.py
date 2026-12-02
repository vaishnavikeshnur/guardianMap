import json
import os
import osmium

PBF_FILE = "data/southern-zone-latest.osm.pbf"
OUTPUT_FILE = "data/infrastructure_points.json"

FACILITY_TYPES = {
    "police": "police_station",
    "hospital": "hospital",
    "fire_station": "fire_station",
    "ambulance_station": "ambulance_station",
    "clinic": "clinic",
    "pharmacy": "pharmacy",
}


class InfrastructureHandler(osmium.SimpleHandler):

    def __init__(self):
        super().__init__()
        self.facilities = []

    def process_location(self, obj, tags, lat, lon):
        amenity = tags.get("amenity")
        healthcare = tags.get("healthcare")

        category = FACILITY_TYPES.get(amenity)

        if not category and healthcare == "hospital":
            category = "hospital"
        elif not category and healthcare == "clinic":
            category = "clinic"

        if not category:
            return

        self.facilities.append(
            {
                "id": str(obj.id),
                "name": tags.get("name", "Unnamed facility"),
                "category": category,
                "latitude": lat,
                "longitude": lon,
                "source": "OpenStreetMap",
            }
        )

    def node(self, n):
        if n.location.valid():
            self.process_location(n, n.tags, n.location.lat, n.location.lon)

    def area(self, a):
        # Area handling is added in a later step.
        pass


def main():
    if not os.path.exists(PBF_FILE):
        raise FileNotFoundError(f"Dataset not found: {PBF_FILE}")

    handler = InfrastructureHandler()

    print("Reading OpenStreetMap dataset...")
    handler.apply_file(PBF_FILE, locations=True)

    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(handler.facilities, file, ensure_ascii=False)

    print(f"Extraction complete: {len(handler.facilities)} facilities")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
