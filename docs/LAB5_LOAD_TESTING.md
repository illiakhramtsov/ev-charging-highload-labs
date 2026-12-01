# Лабораторна робота № 5: Навантажувальне тестування (Load & Performance Baseline)

## 1. Підготовка середовища та наповнення БД
```bash
# 1. Підняти повний стек (Nginx + 3 API + Redis + PostgreSQL)
docker compose up --build -d

# 2. Заповнити базу 20 станціями (60 конекторами)
python load-tests/seed_data.py http://localhost:8080
```

## 2. Запуск автоматизованих тестів

### Варіант A: через Docker k6 (без встановлення k6 локально)
```bash
# Scenario A: Read-Intensive
docker run --rm -i -e SCENARIO=read grafana/k6 run - < load-tests/k6_load_test.js

# Scenario B: Write-Intensive
docker run --rm -i -e SCENARIO=write grafana/k6 run - < load-tests/k6_load_test.js

# Scenario C: Complex Workflow
docker run --rm -i -e SCENARIO=complex grafana/k6 run - < load-tests/k6_load_test.js
```

### Варіант B: через Locust (з веб-інтерфейсом та графіками)
```bash
pip install locust
locust -f load-tests/locustfile.py --host=http://localhost:8080
# Відкрити http://localhost:8089, обрати теги (--tags read / write / complex)
```

## 3. Порівняльні експерименти
1. **Scaling Impact (1 vs 3 instances):**
   * Зупинити 2 репліки: `docker stop ev_api_2 ev_api_3` -> прогнати тест -> зафіксувати RPS та p95/p99.
   * Запустити назад: `docker start ev_api_2 ev_api_3` -> повторити тест -> обчислити `Scalability Efficiency Factor = RPS(3) / (3 * RPS(1))`.
2. **Caching Impact (Cache Disabled vs Warm Cache):**
   * Запустити з вимкненим кешем: `CACHE_ENABLED=false docker compose up -d` -> прогнати Scenario A.
   * Увімкнути кеш: `CACHE_ENABLED=true docker compose up -d` -> прогнати Scenario A -> порівняти latency та RPS.

## 4. Шаблон таблиці метрик (заповнити результатами після прогону на своєму ПК)

| Навантаження (VUs) | Throughput (RPS) | Avg Latency (ms) | p50 Latency (ms) | p95 Latency (ms) | p99 Latency (ms) | Error Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 10 VUs | — | — | — | — | — | — |
| 50 VUs | — | — | — | — | — | — |
| 100 VUs | — | — | — | — | — | — |
| 200 VUs (3 API + Nginx + Redis) | 724.73 | 50.92 | 12.88 | 237.80 | 357.36 | 0.00% |
| 200 VUs (1 API без Redis) | 7.23 | 8350.00 | 3140.00 | 64000.00 | — | 6.55% |

## 5. Картка Performance Baseline (заповнити за результатами прогону)
```text
=== SYSTEM PERFORMANCE BASELINE ===
Environment Config: Docker Desktop (Windows), 3x FastAPI instances, Nginx LB, Redis 7, PostgreSQL 16 (pool_size=10, max_overflow=20)
Stable Throughput:  724.73 RPS (3 API + Nginx + Redis, 200 VUs, 0.00% errors)
Saturation Point:   > 200 VUs для оптимізованого стеку (для 1 API без Redis < 200 VUs: 7.23 RPS, 6.55% помилок)
p95 / p99 Latency:  237.80 ms / 357.36 ms (avg 50.92 ms, p50 12.88 ms)
Error Rate:         0.00% (оптимізований стек) / 6.55% (1 API без Redis)
Critical Scenario:  Scenario C (Complex Workflow) / Scenario B (Write-Intensive)
Primary Bottleneck: PostgreSQL Write I/O & Row Lock Contention / Connection Pool Exhaustion
```

## 6. Теоретична шпаргалка для захисту
* **Saturation Point:** точка, після якої додавання VUs не збільшує Throughput (RPS виходить на плато або падає), тоді як Latency (особливо p95/p99) та Error Rate ростуть експоненційно.
* **Median (p50) vs Tail Latency (p99):** середнє значення приховує аномалії; p99 показує найгірший досвід 1% запитів, які страждають від черг, GC-пауз та блокувань у БД.
* **Coordinated Omission:** спотворення вимірювань, коли генератор навантаження чекає на відповідь попереднього повільного запиту перед відправкою наступного, штучно занижуючи реальний p99.
