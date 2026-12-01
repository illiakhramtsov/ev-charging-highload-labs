# Лабораторна робота № 1: Проєктування архітектури (System Design) та базовий MVP

## 1. Доменна модель (4 інтегровані сутності)
1. **`Station`** (`stations`) — фізична локація зарядної станції (координати, адреса, статус `ONLINE | OFFLINE | MAINTENANCE`).
2. **`Connector`** (`connectors`) — зарядний роз'єм (`TYPE2 | CCS2 | CHADEMO`), потужність, тариф, статус (`AVAILABLE | CHARGING | FAULTED`). Зв'язок `Station 1 : N Connector`.
3. **`ChargingSession`** (`charging_sessions`) — процес зарядки (спожита енергія, поточна потужність, статус `ACTIVE | COMPLETED | FAILED`). Зв'язок `Connector 1 : N ChargingSession` (у базі діє частковий унікальний індекс `uq_one_active_session_per_connector`).
4. **`BillingRecord`** (`billing_records`) — фінансовий чек за завершену сесію (`total_amount`, `currency`, `payment_status`). Зв'язок `ChargingSession 1 : 1 BillingRecord`.

## 2. Специфікація REST API (9 endpoints)
| Метод | Endpoint | Опис | Статус-коди |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Перевірка стану сервісу та БД | `200`, `503` |
| `POST` | `/api/v1/stations` | Створення станції з конекторами | `201`, `422` |
| `GET` | `/api/v1/stations` | Пошук станцій (статус, тип порту, радіус) | `200`, `422` |
| `GET` | `/api/v1/stations/{id}` | Деталі станції та стан конекторів | `200`, `404` |
| `PATCH` | `/api/v1/stations/{id}/status` | Зміна статусу станції | `200`, `404` |
| `POST` | `/api/v1/sessions/start` | Атомарний старт сесії (`SELECT ... FOR UPDATE`) | `201`, `404`, `409` |
| `POST` | `/api/v1/sessions/{id}/telemetry` | Прийом телеметрії активної сесії | `200`, `400`, `404`, `409` |
| `POST` | `/api/v1/sessions/{id}/stop` | Завершення сесії + генерація білінгу | `200`, `404`, `409` |
| `GET` | `/api/v1/sessions/{id}/billing` | Отримання чеку за сесією | `200`, `404` |

## 3. Піковий сценарій навантаження (High-Load Scenario)
**«Вечірній пік + потік телеметрії» (18:00–21:00):** масовий геопошук вільних станцій (`GET /api/v1/stations`), конкурентний старт зарядних сесій (`POST /api/v1/sessions/start`) та безперервний потік оновлень телеметрії кожні 5–10 секунд від активних станцій (`POST /api/v1/sessions/{id}/telemetry`).

## 4. Архітектурна схема Lab 1 (C4 Container Level)
```mermaid
graph TD
    Client["Mobile / Web Client"] -->|HTTP REST JSON :8000| API
    Charger["EV Charger IoT"] -->|HTTP REST JSON :8000| API
    subgraph Docker Network: ev-network
        API["FastAPI Backend Service"]
        DB[("PostgreSQL 16 + Volume pg_data")]
        API -->|SQL / TCP| DB
    end
```

## 5. Аналіз потенційних вузьких місць (Bottleneck Analysis)

1. **Конкурентний старт зарядки на одному конекторі**
   * **Компонент / Операція / Запит:** `POST /api/v1/sessions/start` -> `SELECT ... FOR UPDATE` + `UPDATE connectors`.
   * **Причина (Root Cause):** **Lock Contention** (конкуренція за блокування рядків у БД) при одночасних запитах на один порт.
   * **Симптоматика та прояв:** Зростання **Latencies p99**, збільшення кількості `409 Conflict` / таймаутів транзакцій, падіння **Throughput/RPS**.

2. **Інтенсивний синхронний запис телеметрії**
   * **Компонент / Операція / Запит:** `POST /api/v1/sessions/{id}/telemetry` -> часті `UPDATE charging_sessions`.
   * **Причина (Root Cause):** **Disk I/O Wait** (запис у WAL та оновлення індексів) і **Connection Pool Exhaustion** між Backend та PostgreSQL.
   * **Симптоматика та прояв:** Черга очікування вільного з'єднання з БД, стрибок Disk I/O, деградація **p95/p99 latency** для всієї системи, помилки `503`.

3. **Геопошук та фільтрація станцій**
   * **Компонент / Операція / Запит:** `GET /api/v1/stations` -> `JOIN stations + connectors` та обчислення відстані Гаверсинуса.
   * **Причина (Root Cause):** **Full Table Scan** при зростанні таблиці без геопросторових індексів (PostGIS) та відсутність кешування для read-intensive запитів.
   * **Симптоматика та прояв:** Високе навантаження на **CPU** backend/БД, нелінійне зростання **p99 latency**, зниження максимального **RPS** на читання.

## 6. Перевірка персистентності на захисті
```bash
docker compose -f docker-compose.lab1.yml up --build -d
# Створити станцію через http://localhost:8000/docs
docker compose -f docker-compose.lab1.yml restart db
# Виконати GET /api/v1/stations — дані збережені завдяки Docker Volume pg_data
```
