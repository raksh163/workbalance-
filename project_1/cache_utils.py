import logging

from django.core.cache import cache
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

WORKLOAD_CACHE_KEY = "manager_workload"
WORKLOAD_CACHE_TIMEOUT = 60


def get_cached_workload():
    try:
        return cache.get(WORKLOAD_CACHE_KEY)
    except (RedisError, OSError):
        logger.warning("Workload cache read failed")
        return None


def set_cached_workload(data):
    try:
        cache.set(
            WORKLOAD_CACHE_KEY,
            data,
            WORKLOAD_CACHE_TIMEOUT
        )
    except (RedisError, OSError):
        logger.warning("Workload cache write failed")


def invalidate_workload_cache():
    try:
        cache.delete(WORKLOAD_CACHE_KEY)
    except (RedisError, OSError):
        logger.warning("Workload cache invalidation failed")