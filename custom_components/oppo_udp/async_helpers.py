"""Async helper utilities."""

import asyncio
from collections.abc import Callable
from functools import wraps, partial
from typing import Any, Optional, TypeVar

T = TypeVar("T")


def async_wrap(func: Callable[..., T]) -> Callable[..., asyncio.Future[T]]:
    """Wrap a synchronous function to run in an executor.
    
    This allows blocking I/O operations to be called from async code
    without blocking the event loop.
    
    Args:
        func: The synchronous function to wrap.
        
    Returns:
        An async function that runs the original function in an executor.
    """
    @wraps(func)
    async def run(
        *args: Any,
        loop: Optional[asyncio.AbstractEventLoop] = None,
        executor: Optional[Any] = None,
        **kwargs: Any,
    ) -> T:
        if loop is None:
            loop = asyncio.get_running_loop()
        pfunc = partial(func, *args, **kwargs)
        return await loop.run_in_executor(executor, pfunc)
    
    return run 
