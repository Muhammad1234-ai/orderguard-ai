import time

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def call_with_retry(
    func,
    *args,
    max_attempts: int = 4,
    base_delay: float = 2.0,
    **kwargs,
):
    """Execute any LLM API call with smart backoff for transient HTTP errors."""
    for attempt in range(1, max_attempts + 1):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # Google SDK uses `.code`, OpenAI-compatible SDKs use `.status_code`
            status_code = getattr(e, "code", None) or getattr(e, "status_code", None)
            if status_code not in RETRYABLE_STATUS_CODES:
                raise

            if attempt == max_attempts:
                print(f"  [ERROR] Failed after {max_attempts} attempts (HTTP {status_code}).")
                raise

            if status_code == 429:
                delay = 15.0 * attempt
            else:
                delay = base_delay * (2 ** (attempt - 1))

            print(
                f"  [RETRY] Temporary error (HTTP {status_code}). "
                f"Attempt {attempt}/{max_attempts} failed. Retrying in {delay:.1f}s..."
            )
            time.sleep(delay)