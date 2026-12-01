"""Locust load testing script covering Scenarios A (Read), B (Write), and C (Complex Workflow).

Run:
    pip install locust
    locust -f load-tests/locustfile.py --host=http://localhost:8080
"""
import random
from locust import HttpUser, between, tag, task


class EVPlatformUser(HttpUser):
    wait_time = between(0.1, 0.3)

    @tag("read")
    @task(5)
    def scenario_a_read_stations(self):
        """Scenario A: Read-Intensive (hits Redis Cache-Aside / PostgreSQL)."""
        self.client.get(
            "/api/v1/stations?connector_type=CCS2&lat=48.29&lon=25.93&radius_km=15",
            name="/api/v1/stations [search]",
        )
        station_id = random.randint(1, 20)
        self.client.get(f"/api/v1/stations/{station_id}", name="/api/v1/stations/{id}")

    @tag("write")
    @task(2)
    def scenario_b_write_station(self):
        """Scenario B: Write-Intensive (DB INSERT + Cache Invalidation)."""
        payload = {
            "name": f"Locust Station {random.randint(1000, 999999)}",
            "address": "Chernivtsi, Load Test Blvd 1",
            "latitude": 48.2915,
            "longitude": 25.9352,
            "status": "ONLINE",
            "connectors": [
                {"connector_type": "CCS2", "max_power_kw": 120.0, "price_per_kwh": 16.5}
            ],
        }
        self.client.post("/api/v1/stations", json=payload, name="POST /api/v1/stations")

    @tag("complex")
    @task(1)
    def scenario_c_complex_workflow(self):
        """Scenario C: End-to-end charging lifecycle (Create -> Start -> Telemetry -> Stop -> Billing)."""
        station_resp = self.client.post(
            "/api/v1/stations",
            json={
                "name": f"Workflow Hub {random.randint(1000, 999999)}",
                "address": "Chernivtsi, Workflow St 7",
                "latitude": 48.295,
                "longitude": 25.94,
                "status": "ONLINE",
                "connectors": [
                    {"connector_type": "CCS2", "max_power_kw": 100.0, "price_per_kwh": 16.0}
                ],
            },
            name="Workflow: 1. Create Station",
        )
        if station_resp.status_code != 201:
            return
        connector_id = station_resp.json()["connectors"][0]["id"]

        start_resp = self.client.post(
            "/api/v1/sessions/start",
            json={"connector_id": connector_id, "user_id": f"locust_{random.randint(1, 10000)}"},
            name="Workflow: 2. Start Session",
        )
        if start_resp.status_code != 201:
            return
        session_id = start_resp.json()["id"]

        self.client.post(
            f"/api/v1/sessions/{session_id}/telemetry",
            json={"energy_kwh": 15.25, "current_power_kw": 55.0},
            name="Workflow: 3. Telemetry",
        )
        self.client.post(
            f"/api/v1/sessions/{session_id}/stop",
            name="Workflow: 4. Stop Session",
        )
        self.client.get(
            f"/api/v1/sessions/{session_id}/billing",
            name="Workflow: 5. Get Billing",
        )
