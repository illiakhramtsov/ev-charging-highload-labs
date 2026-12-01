"""Seeds 20 realistic EV charging stations via API before running load tests."""
import json
import sys
import urllib.request

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"


def seed():
    print(f"Seeding 20 EV charging stations into {BASE_URL} ...")
    created = 0
    for i in range(1, 21):
        payload = {
            "name": f"EcoCharge Hub #{i}",
            "address": f"Chernivtsi, Station Ave {i}",
            "latitude": 48.2800 + (i * 0.002),
            "longitude": 25.9200 + (i * 0.002),
            "status": "ONLINE",
            "connectors": [
                {"connector_type": "CCS2", "max_power_kw": 120.0, "price_per_kwh": 16.50},
                {"connector_type": "TYPE2", "max_power_kw": 22.0, "price_per_kwh": 12.00},
                {"connector_type": "CHADEMO", "max_power_kw": 50.0, "price_per_kwh": 15.00},
            ],
        }
        req = urllib.request.Request(
            f"{BASE_URL}/api/v1/stations",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 201:
                created += 1
    print(f"Successfully created {created} stations (60 connectors).")


if __name__ == "__main__":
    seed()
