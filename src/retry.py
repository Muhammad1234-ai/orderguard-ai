import time
from typing import Callable, TypeVar

from google.genai.errors import APIError

T = TypeVar("T")

# Only retry temporary server/rate-limit errors, never bad code/404 errors
RETRYABLE_STATUS_CODES = {429, 500, 503, 504}


def call_with_retry(
    func: Callable[..., T],
    *args,
    max_retries: int = 3,
    base_delay: float = 2.0,
    **kwargs,
) -> T:
    """Run an API function with exponential backoff on transient failures."""
    for attempt in range(1, max_retries + 1):
        try:
            return func(*args, **kwargs)
        except (APIError, ConnectionError, TimeoutError) as exc:
            if isinstance(exc, APIError):
                status_code = getattr(exc, "code", None)
                if status_code not in RETRYABLE_STATUS_CODES:
                    raise
                error_label = f"HTTP {status_code}"
            else:
                error_label = type(exc).__name__

            if attempt == max_retries:
                print(f"  [ERROR] Failed after {max_retries} attempts ({error_label}).")
                raise

            wait_seconds = base_delay * (2 ** (attempt - 1))
            print(
                f"  [RETRY] Temporary error ({error_label}). "
                f"Attempt {attempt}/{max_retries} failed. Retrying in {wait_seconds:.1f}s..."
            )
            time.sleep(wait_seconds)