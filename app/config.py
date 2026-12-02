import os


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("Не задана переменная окружения DATABASE_URL, см. .env.example")
    return url


def pool_min_size() -> int:
    return int(os.getenv("DB_POOL_MIN_SIZE") or 1)


def pool_max_size() -> int:
    return int(os.getenv("DB_POOL_MAX_SIZE") or 10)
