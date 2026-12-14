import time

CACHE_SECONDS = 60
last_check = 0
last_status = "ok"


def ask_llm(message):
    return f"you said: {message}"


def llm_status():
    global last_check, last_status
    if time.time() - last_check > CACHE_SECONDS:
        try:
            ask_llm("ping")
            last_status = "ok"
        except Exception:
            last_status = "down"
        last_check = time.time()
    return last_status
