import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any, TypeVar

logger = logging.getLogger(__name__)
T = TypeVar("T")


async def retry_async(
    fn: Callable[..., Coroutine[Any, Any, T]],
    *args: Any,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
    **kwargs: Any,
) -> T:
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await fn(*args, **kwargs)
        except exceptions as e:
            last_exc = e
            if attempt == max_attempts:
                break
            wait = base_delay * (backoff ** (attempt - 1))
            logger.warning("Attempt %d/%d failed: %s. Retrying in %.1fs", attempt, max_attempts, e, wait)
            await asyncio.sleep(wait)
    raise last_exc  # type: ignore[misc]
