import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://host.docker.internal:8080';
const SCENARIO = __ENV.SCENARIO || 'read'; // read | write | complex

export const options = {
  stages: [
    // Warm-up phase (connection pools, DNS, cache warming)
    { duration: '15s', target: 10 },
    // Staging Ramp-Up: 10 -> 50 -> 100 -> 200 VUs
    { duration: '30s', target: 50 },
    { duration: '30s', target: 100 },
    { duration: '30s', target: 200 },
    // Cool-down
    { duration: '15s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.05'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
  },
};

const headers = { 'Content-Type': 'application/json' };

function runReadScenario() {
  const listRes = http.get(
    `${BASE_URL}/api/v1/stations?connector_type=CCS2&lat=48.29&lon=25.93&radius_km=15`
  );
  check(listRes, { 'list status 200': (r) => r.status === 200 });

  const stationId = Math.floor(Math.random() * 20) + 1;
  const itemRes = http.get(`${BASE_URL}/api/v1/stations/${stationId}`);
  check(itemRes, { 'item status 200 or 404': (r) => r.status === 200 || r.status === 404 });
  sleep(0.1);
}

function runWriteScenario() {
  const payload = JSON.stringify({
    name: `LoadTest Station ${__VU}-${__ITER}`,
    address: `Test Street ${__ITER}`,
    latitude: 48.2915,
    longitude: 25.9352,
    status: 'ONLINE',
    connectors: [
      { connector_type: 'CCS2', max_power_kw: 150.0, price_per_kwh: 17.0 },
    ],
  });
  const res = http.post(`${BASE_URL}/api/v1/stations`, payload, { headers });
  check(res, { 'create station 201': (r) => r.status === 201 });
  sleep(0.1);
}

function runComplexScenario() {
  const stationPayload = JSON.stringify({
    name: `Workflow Station ${__VU}-${__ITER}`,
    address: `Workflow Ave ${__ITER}`,
    latitude: 48.295,
    longitude: 25.94,
    status: 'ONLINE',
    connectors: [
      { connector_type: 'CCS2', max_power_kw: 100.0, price_per_kwh: 16.0 },
    ],
  });
  const stRes = http.post(`${BASE_URL}/api/v1/stations`, stationPayload, { headers });
  if (!check(stRes, { 'workflow station 201': (r) => r.status === 201 })) return;

  const connectorId = stRes.json('connectors.0.id');

  const startRes = http.post(
    `${BASE_URL}/api/v1/sessions/start`,
    JSON.stringify({ connector_id: connectorId, user_id: `vu_${__VU}` }),
    { headers }
  );
  if (!check(startRes, { 'workflow start 201': (r) => r.status === 201 })) return;

  const sessionId = startRes.json('id');

  const telRes = http.post(
    `${BASE_URL}/api/v1/sessions/${sessionId}/telemetry`,
    JSON.stringify({ energy_kwh: 14.5, current_power_kw: 60.0 }),
    { headers }
  );
  check(telRes, { 'workflow telemetry 200': (r) => r.status === 200 });

  const stopRes = http.post(`${BASE_URL}/api/v1/sessions/${sessionId}/stop`, null, { headers });
  check(stopRes, { 'workflow stop 200': (r) => r.status === 200 });

  const billRes = http.get(`${BASE_URL}/api/v1/sessions/${sessionId}/billing`);
  check(billRes, { 'workflow billing 200': (r) => r.status === 200 });
  sleep(0.2);
}

export default function () {
  if (SCENARIO === 'write') {
    runWriteScenario();
  } else if (SCENARIO === 'complex') {
    runComplexScenario();
  } else {
    runReadScenario();
  }
}
