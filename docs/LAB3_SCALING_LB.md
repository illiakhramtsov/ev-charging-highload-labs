

# Лабораторна робота № 3: Горизонтальне масштабування та Балансування навантаження

## 1. Інкапсуляція мережі та пул серверів
У `docker-compose.lab3.yml` розгорнуто **3 репліки** (`api-1`, `api-2`, `api-3`), які **не проброшені** на порти хоста. Єдина точка входу — **Nginx Reverse Proxy** на `http://localhost:8080`.

## 2. Алгоритми балансування (готові конфіги у папці `nginx/`)
* `nginx.round_robin.conf` — циклічний рівномірний розподіл (активний за замовчуванням).
* `nginx.least_conn.conf` — спрямовує запит на вузол із найменшою кількістю активних з'єднань.
* `nginx.weighted.conf` — ваговий розподіл (`weight=3, 2, 1`) для гетерогенних серверів.
* `nginx.ip_hash.conf` — прив'язка клієнта за IP.

**Live-переключення алгоритму на захисті:**
```bash
cp nginx/nginx.least_conn.conf nginx/nginx.conf
docker exec ev_nginx nginx -s reload
```

## 3. Експеримент із асиметричним навантаженням
У `docker-compose.lab3.yml` для `api-2` достатньо виставити `ARTIFICIAL_DELAY_MS: "300"` і перезапустити (`docker compose -f docker-compose.lab3.yml up -d`):
* При **Round Robin** кожен 3-й запит гарантовано потрапляє на повільний `api-2`, через що **p99 latency** різко зростає (>300 мс), а швидкі вузли недозавантажені.
* При **Least Connections** Nginx бачить накопичення активних запитів на `api-2` і автоматично перерозподіляє більшість трафіку на швидкі `api-1` та `api-3`, суттєво знижуючи загальний p95/p99.

## 4. Health Checks та симуляція аварії
* Ендпоінт `GET /health` виконує `SELECT 1` у PostgreSQL і повертає `503`, якщо БД недоступна.
* У Nginx налаштовано пасивний health check (`max_fails=2 fail_timeout=10s`) та `proxy_next_upstream error timeout http_500 http_502 http_503 http_504;`.
* **Перевірка на захисті:** виконати `docker stop ev_api_2` і надіслати серію запитів на `http://localhost:8080/api/v1/stations` — клієнт не отримає жодної помилки `5xx`, трафік піде на `api-1` та `api-3`.

## 5. Нові Bottlenecks після масштабування compute-шару
Після додавання 3+ екземплярів FastAPI вузьке місце зміщується з CPU бекенду на:
1. **PostgreSQL Connection Pool & Locks:** кожен новий інстанс відкриває власний пул з'єднань (`pool_size=10 + max_overflow=20` × N інстансів), що швидко наближається до `max_connections` БД.
2. **Single Point of Failure (SPOF) на рівні Nginx:** усувається в production через пару балансувальників (Active-Passive з **Keepalived / VRRP**) або **DNS Round Robin / Anycast**.
