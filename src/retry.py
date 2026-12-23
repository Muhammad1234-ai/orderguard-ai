import time
from google.genai.errors import APIError

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def call_with_retry(
    func,
    *args,
    max_attempts: int = 4,
    base_delay: float = 2.0,
    **kwargs,
):
    """Execute a Gemini API call with smart backoff for transient errors."""
    for attempt in range(1, max_attempts + 1):
        try:
            return func(*args, **kwargs)
        except APIError as e:
            status_code = getattr(e, "code", None)
            if status_code not in RETRYABLE_STATUS_CODES:
                raise

            if attempt == max_attempts:
                print(f"  [ERROR] Failed after {max_attempts} attempts (HTTP {status_code}).")
                raise

            # HTTP 429 (rate limit) needs a longer cooldown than a brief 503 glitch
            if status_code == 429:
                delay = 15.0 * attempt
            else:
                delay = base_delay * (2 ** (attempt - 1))

            print(
                f"  [RETRY] Temporary error (HTTP {status_code}). "
                f"Attempt {attempt}/{max_attempts} failed. Retrying in {delay:.1f}s..."
            )
            time.sleep(delay)