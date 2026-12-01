import hashlib
import json
import logging
from typing import Any

import redis
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger("ev_cache")


class DistributedCache:
    """Redis Cache-Aside wrapper with deterministic key design and graceful fallback."""

    def __init__(self) -> None:
        self.enabled = settings.CACHE_ENABLED
        self.ttl = settings.CACHE_TTL_SECONDS
        self._client: redis.Redis | None = None
        if self.enabled:
            self._client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )

    @staticmethod
    def station_item_key(station_id: int) -> str:
        return f"ev:stations:item:{station_id}"

    @staticmethod
    def station_list_key(
        status: str | None,
        connector_type: str | None,
        lat: float | None,
        lon: float | None,
        radius_km: float | None,
    ) -> str:
        raw_params = json.dumps(
            {
                "status": status.upper() if status else None,
                "connector_type": connector_type.upper() if connector_type else None,
                "lat": round(lat, 4) if lat is not None else None,
                "lon": round(lon, 4) if lon is not None else None,
                "radius_km": round(radius_km, 2) if radius_km is not None else None,
            },
            sort_keys=True,
        )
        params_hash = hashlib.sha256(raw_params.encode("utf-8")).hexdigest()[:16]
        return f"ev:stations:list:{params_hash}"

    def is_healthy(self) -> str:
        if not self.enabled or self._client is None:
            return "disabled"
        try:
            return "connected" if self._client.ping() else "degraded"
        except RedisError:
            return "degraded"

    def get_json(self, key: str) -> tuple[Any | None, str]:
        """Returns (value_or_none, cache_status: HIT | MISS | BYPASS)."""
        if not self.enabled or self._client is None:
            return None, "BYPASS"
        try:
            raw = self._client.get(key)
            if raw is None:
                return None, "MISS"
            return json.loads(raw), "HIT"
        except RedisError as exc:
            logger.warning("Redis GET failed (fallback to DB): %s", exc)
            return None, "BYPASS"

    def set_json(self, key: str, data: Any, ttl: int | None = None) -> None:
        if not self.enabled or self._client is None:
            return
        try:
            self._client.setex(key, ttl or self.ttl, json.dumps(data, default=str))
        except RedisError as exc:
            logger.warning("Redis SETEX failed (ignored): %s", exc)

    def invalidate_station(self, station_id: int | None = None) -> None:
        """Invalidates specific station item cache and all station list queries."""
        if not self.enabled or self._client is None:
            return
        try:
            keys_to_delete: list[str] = []
            if station_id is not None:
                keys_to_delete.append(self.station_item_key(station_id))
            for key in self._client.scan_iter(match="ev:stations:list:*", count=100):
                keys_to_delete.append(key)
            if keys_to_delete:
                self._client.delete(*keys_to_delete)
        except RedisError as exc:
            logger.warning("Redis invalidation failed (ignored): %s", exc)


cache = DistributedCache()
