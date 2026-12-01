# EV Charging Network Platform (Лабораторні роботи № 1–5)

**Виконав:** Храмцов Ілля Костянтинович (індивідуальне виконання)  
**Предметна область:** Платформа управління мережею зарядних станцій для електромобілів  
**Стек технологій:** Python 3.12, FastAPI, SQLAlchemy 2.0, PostgreSQL 16, Redis 7, Nginx 1.27, Docker Compose, k6 / Locust.

---

## Загальна архітектура системи (Фінальна версія: Labs 1–5)

```mermaid
graph TD
    Client["Mobile / Web Client (Водії)"] -->|HTTP/HTTPS :8080| LB
    Charger["EV Charger IoT (Телеметрія)"] -->|HTTP/HTTPS :8080| LB

    subgraph Docker Network: ev-network
        LB["Nginx Reverse Proxy / Load Balancer<br/>(Round Robin / Least Conn / Passive Health Checks)"]
        API1["Backend Instance: api-1<br/>(FastAPI Stateless)"]
        API2["Backend Instance: api-2<br/>(FastAPI Stateless)"]
        API3["Backend Instance: api-3<br/>(FastAPI Stateless)"]
        Redis[("Redis 7<br/>Distributed Cache-Aside")]
        DB[("PostgreSQL 16<br/>Primary Persistence + Volume")]

        LB --> API1
        LB --> API2
        LB --> API3

        API1 & API2 & API3 -->|Cache Lookup / Invalidation| Redis
        API1 & API2 & API3 -->|SQL / Connection Pool| DB
    end
```

---

## Детермінований запуск для кожної лабораторної роботи

> **Примітка:** PostgreSQL проброшено на хост-порт `5433` (`5433:5432`), щоб уникнути конфлікту з локально встановленим PostgreSQL на Windows.

| Лабораторна | Команда запуску | Точка входу (Swagger / API) |
| :--- | :--- | :--- |
| **Lab 1** (Baseline MVP) | `docker compose -f docker-compose.lab1.yml up --build -d` | `http://localhost:8000/docs` |
| **Lab 2** (Stateless 2 instances) | `docker compose -f docker-compose.lab2.yml up --build -d` | `http://localhost:8001/docs` та `http://localhost:8002/docs` |
| **Lab 3** (Nginx LB + 3 instances) | `docker compose -f docker-compose.lab3.yml up --build -d` | `http://localhost:8080/docs` |
| **Lab 4 & 5** (Full Stack + Redis) | `docker compose up --build -d` | `http://localhost:8080/docs` |

Зупинити контейнери (зі збереженням даних у volume `pg_data`):
```bash
docker compose down
```

---

## Матриця відповідальності (RACI)

| Модуль / Етап | Храмцов І.К. |
| :--- | :---: |
| Доменний аналіз, DDL-схема PostgreSQL, індекси | **R / A** |
| Backend REST API (FastAPI, бізнес-логіка, транзакції) | **R / A** |
| Рефакторинг до Stateless, `X-Instance-ID`, Resilience Testing | **R / A** |
| Конфігурація Nginx Load Balancer та Health Checks | **R / A** |
| Інтеграція Redis Cache-Aside, TTL, Invalidation, Fallback | **R / A** |
| Навантажувальне тестування (k6 / Locust) та Performance Baseline | **R / A** |

---

## Детальні звіти по кожній лабораторній роботі

* [Лабораторна робота № 1 — System Design та Bottleneck Analysis](docs/LAB1_SYSTEM_DESIGN.md)
* [Лабораторна робота № 2 — Stateless Architecture та State Audit](docs/LAB2_STATELESS.md)
* [Лабораторна робота № 3 — Horizontal Scaling та Load Balancing](docs/LAB3_SCALING_LB.md)
* [Лабораторна робота № 4 — Distributed Caching (Redis) та Fallback](docs/LAB4_CACHING.md)
* [Лабораторна робота № 5 — Load & Performance Baseline (k6 / Locust)](docs/LAB5_LOAD_TESTING.md)
