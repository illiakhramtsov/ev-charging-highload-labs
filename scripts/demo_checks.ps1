# PowerShell demo script for verifying Labs 1-4 on Windows
param(
    [string]$BaseUrl = "http://localhost:8080"
)

Write-Host "=== 1. Health Check & Load Balancing Distribution (6 requests) ===" -ForegroundColor Cyan
for ($i = 1; $i -le 6; $i++) {
    $resp = Invoke-WebRequest -Uri "$BaseUrl/health" -Method GET -UseBasicParsing
    Write-Host "Req #$i -> Instance: $($resp.Headers['X-Instance-ID']) | Time: $($resp.Headers['X-Response-Time-Ms']) ms | Body: $($resp.Content)"
}

Write-Host "`n=== 2. Create Station (POST /api/v1/stations) ===" -ForegroundColor Cyan
$stationBody = @{
    name = "Bukovyna Fast Charge"
    address = "Chernivtsi, Holovna St 265A"
    latitude = 48.2681
    longitude = 25.9512
    status = "ONLINE"
    connectors = @(
        @{ connector_type = "CCS2"; max_power_kw = 120; price_per_kwh = 16.50 }
    )
} | ConvertTo-Json -Depth 4

$createResp = Invoke-WebRequest -Uri "$BaseUrl/api/v1/stations" -Method POST -Body $stationBody -ContentType "application/json" -UseBasicParsing
$station = $createResp.Content | ConvertFrom-Json
$stationId = $station.id
$connectorId = $station.connectors[0].id
Write-Host "Created Station ID=$stationId, Connector ID=$connectorId (Handled by $($createResp.Headers['X-Instance-ID']))"

Write-Host "`n=== 3. Cache MISS vs HIT Check (GET /api/v1/stations/$stationId) ===" -ForegroundColor Cyan
$r1 = Invoke-WebRequest -Uri "$BaseUrl/api/v1/stations/$stationId" -Method GET -UseBasicParsing
Write-Host "1st GET -> X-Cache: $($r1.Headers['X-Cache']) | Time: $($r1.Headers['X-Response-Time-Ms']) ms | Instance: $($r1.Headers['X-Instance-ID'])"

$r2 = Invoke-WebRequest -Uri "$BaseUrl/api/v1/stations/$stationId" -Method GET -UseBasicParsing
Write-Host "2nd GET -> X-Cache: $($r2.Headers['X-Cache']) | Time: $($r2.Headers['X-Response-Time-Ms']) ms | Instance: $($r2.Headers['X-Instance-ID'])"

Write-Host "`n=== 4. Full Charging Lifecycle (Start -> Telemetry -> Stop -> Billing) ===" -ForegroundColor Cyan
$startResp = Invoke-WebRequest -Uri "$BaseUrl/api/v1/sessions/start" -Method POST -Body (@{ connector_id = $connectorId; user_id = "driver_01" } | ConvertTo-Json) -ContentType "application/json" -UseBasicParsing
$session = $startResp.Content | ConvertFrom-Json
$sessionId = $session.id
Write-Host "Started Session ID=$sessionId (Instance: $($startResp.Headers['X-Instance-ID']))"

$telResp = Invoke-WebRequest -Uri "$BaseUrl/api/v1/sessions/$sessionId/telemetry" -Method POST -Body (@{ energy_kwh = 18.4; current_power_kw = 85.0 } | ConvertTo-Json) -ContentType "application/json" -UseBasicParsing
Write-Host "Telemetry updated -> Status: $($telResp.StatusCode) (Instance: $($telResp.Headers['X-Instance-ID']))"

$stopResp = Invoke-WebRequest -Uri "$BaseUrl/api/v1/sessions/$sessionId/stop" -Method POST -UseBasicParsing
Write-Host "Stopped Session -> Billing: $($stopResp.Content)"

Write-Host "`n=== 5. Verify Cache Invalidation after Mutation ===" -ForegroundColor Cyan
$r3 = Invoke-WebRequest -Uri "$BaseUrl/api/v1/stations/$stationId" -Method GET -UseBasicParsing
Write-Host "GET after stop -> X-Cache: $($r3.Headers['X-Cache']) (Expected MISS because station cache was invalidated)"
