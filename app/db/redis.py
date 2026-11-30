import logging
import redis

from app.core.config import settings

logger = logging.getLogger(__name__)


def _build_redis_client() -> redis.Redis | None:
    if not settings.REDIS_URL:
        if settings.APP_ENV.lower() in {"production", "prod"}:
            raise RuntimeError("REDIS_URL é obrigatório em produção para revogação de tokens.")
        logger.warning("REDIS_URL não configurado; recursos Redis estão desabilitados.")
        return None
    try:
        client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        client.ping()
        return client
    except Exception as exc:
        if settings.APP_ENV.lower() in {"production", "prod"}:
            raise RuntimeError("Redis indisponível; inicialização interrompida para não desativar a revogação de tokens.") from exc
        logger.warning("Redis indisponível; recursos Redis desabilitados. erro=%s", exc)
        return None


redis_client = _build_redis_client()


def blacklist_token(token: str, expire_seconds: int = 3600) -> None:
    if not redis_client:
        if settings.APP_ENV.lower() in {"production", "prod"}:
            raise RuntimeError("Não é possível revogar tokens sem Redis.")
        return
    redis_client.setex(f"blacklist:{token}", expire_seconds, "1")


def is_token_blacklisted(token: str) -> bool:
    if not redis_client:
        if settings.APP_ENV.lower() in {"production", "prod"}:
            raise RuntimeError("Não é possível validar revogação sem Redis.")
        return False
    return redis_client.exists(f"blacklist:{token}") == 1


def cache_set(key: str, value: str, expire: int = 300) -> None:
    if redis_client:
        redis_client.setex(key, expire, value)


def cache_get(key: str) -> str | None:
    return redis_client.get(key) if redis_client else None


def cache_delete(key: str) -> None:
    if redis_client:
        redis_client.delete(key)
