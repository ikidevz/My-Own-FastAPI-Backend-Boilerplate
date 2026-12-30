import redis


def connect(url: str) -> redis.Redis:
    return redis.Redis.from_url(url)
