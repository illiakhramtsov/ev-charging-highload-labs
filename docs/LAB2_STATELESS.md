# Лабораторна робота № 2: Архітектура без стану (Stateless Application Architecture)

## 1. Аудит та класифікація стану (State Audit)
| Категорія | Елементи в системі | Рішення |
| :--- | :--- | :--- |
| **Ephemeral / Local Safe** | Обчислення відстані Гаверсинуса, час обробки запиту (`X-Response-Time-Ms`), `INSTANCE_ID`, локальні логи uvicorn | Залишено в пам'яті процесу (живе лише в межах одного HTTP-запиту) |
| **Shared / Externalized** | Станції, конектори, активні зарядні сесії, телеметрія, білінг, блокування конекторів | Повністю винесено в PostgreSQL (+ Redis у Lab 4) |
| **Critical Stateful Dependencies (Вилучено)** | In-memory словники активних сесій, локальні `threading.Lock`, локальні кеші в змінних Python | **Повністю відсутні в коді.** Атомарність забезпечена через транзакції БД (`SELECT ... FOR UPDATE`) та частковий унікальний індекс |

## 2. Специфікація Stateless Request Flow (`POST /api/v1/sessions/start`)
1. Клієнт надсилає `connector_id` та `user_id` на **будь-який** екземпляр API.
2. Middleware фіксує старт запиту (жодного збереження бізнес-стану в RAM).
3. Сервіс відкриває транзакцію в PostgreSQL та виконує `SELECT ... FOR UPDATE` для рядка `connectors`.
4. Перевіряє статуси станції (`ONLINE`) та конектора (`AVAILABLE`), атомарно змінює статус конектора на `CHARGING` і вставляє запис у `charging_sessions`.
5. Після `commit()` і закриття `SessionLocal` у пам'яті Python-процесу не залишається жодного стану. Відповідь повертається із заголовком `X-Instance-ID`.

## 3. Архітектурна схема Lab 2 (Multi-Instance Stateless)
```mermaid
graph TD
    Client["Client / cURL / Postman"] -->|Port 8001| API1
    Client -->|Port 8002| API2
    subgraph Docker Network: ev-network
        API1["Stateless Backend: api-1 (X-Instance-ID: api-1)"]
        API2["Stateless Backend: api-2 (X-Instance-ID: api-2)"]
        DB[("PostgreSQL 16 (Shared State)")]
        API1 --> DB
        API2 --> DB
    end
```

## 4. Інструкція для тестування Cross-Instance Consistency та Instance Loss
```bash
docker compose -f docker-compose.lab2.yml up --build -d
```
1. **Cross-Instance Consistency:**
   * `POST http://localhost:8001/api/v1/stations` (відповідь містить `X-Instance-ID: api-1`)
   * `GET http://localhost:8002/api/v1/stations` (відповідь містить `X-Instance-ID: api-2` і повертає щойно створену станцію)
   * `POST http://localhost:8002/api/v1/sessions/start` -> `POST http://localhost:8001/api/v1/sessions/1/telemetry` -> `POST http://localhost:8002/api/v1/sessions/1/stop`.
2. **Restart / Instance Loss Scenario:**
   * Запустити сесію на `api-1` (`:8001`).
   * Аварійно зупинити контейнер: `docker stop ev_api_1`.
   * Завершити цю ж сесію на `api-2` (`:8002`) — бізнес-стан збережений, чек сформований коректно.
