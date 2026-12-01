# Лабораторна робота № 4: Розподілене кешування (Redis) та узгодженість даних

## 1. Обґрунтування вибору об'єктів кешування
Для кешування обрано **Read-Intensive** операції:
* `GET /api/v1/stations` (пошук станцій із фільтрацією та геопошуком)
* `GET /api/v1/stations/{id}` (картка станції та статуси конекторів)

**Критерії:** співвідношення читання до запису становить ~20:1 (водії постійно відкривають карту, тоді як станції додаються рідко), а сам запит виконує `JOIN` із таблицею `connectors` та розрахунок відстані.

## 2. Схема ключів (Cache Key Design) та TTL
* Деталі станції: `ev:stations:item:{station_id}`
* Пошук за фільтрами: `ev:stations:list:{sha256(normalized_params)[:16]}`
* **TTL:** `60 секунд` (конфігурується через `CACHE_TTL_SECONDS`). Політика витіснення в Redis: `allkeys-lru` з лімітом `128mb`.

## 3. Паттерн Cache-Aside та Інвалідація
* **Читання:** перевірка ключа в Redis -> при `HIT` повернення JSON (`X-Cache: HIT`) без запиту до PostgreSQL; при `MISS` читання з БД, запис у Redis з TTL та повернення (`X-Cache: MISS`).
* **Інвалідація (Active Invalidation):** при виконанні `POST /api/v1/stations`, `PATCH /api/v1/stations/{id}/status`, `POST /api/v1/sessions/start`, `POST /api/v1/sessions/{id}/stop` автоматично видаляється ключ конкретної станції (`ev:stations:item:{id}`) та всі ключі списків (`ev:stations:list:*` через безпечний `SCAN`).

## 4. Демонстрація метрик та Fallback (Graceful Degradation)
1. **Cold vs Hot Request:**
   * 1-й запит `GET /api/v1/stations/1` -> `X-Cache: MISS` (звернення до БД).
   * 2-й запит `GET /api/v1/stations/1` -> `X-Cache: HIT` (відповідь з Redis, менший `X-Response-Time-Ms`).
2. **Інвалідація:**
   * Виконати `PATCH /api/v1/stations/1/status` або старт/стоп сесії -> наступний `GET` поверне `X-Cache: MISS` та свіжі дані.
3. **Аварійна зупинка Redis (Fallback Test):**
   ```bash
   docker stop ev_redis
   ```
   Повторити `GET http://localhost:8080/api/v1/stations/1` — завдяки коротким таймаутам (`0.5s`) і перехопленню `RedisError` бекенд автоматично переходить на пряму роботу з PostgreSQL, повертаючи `200 OK` та `X-Cache: BYPASS`.

## 5. Теоретична шпаргалка для захисту
* **Cache Stampede (Thundering Herd):** одночасне закінчення TTL популярного ключа викликає лавину запитів у БД (рішення: distributed lock, probabilistic early expiration).
* **Cache Avalanche:** масове закінчення TTL багатьох ключів одночасно (рішення: додавання випадкового jitter до TTL).
* **Expiration vs Invalidation:** Expiration — пасивне видалення за таймером (TTL); Invalidation — активне примусове видалення/оновлення при мутації даних.
