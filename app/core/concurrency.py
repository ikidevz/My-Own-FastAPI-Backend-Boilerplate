from app.core.errors import error_response


class ConcurrencyLimit:
    """Sheds load beyond `limit` requests in flight, per process."""
    def __init__(self, app, limit: int):
        self.app, self.limit, self.active = app, limit, 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] == "/health":
            return await self.app(scope, receive, send)
        if self.active >= self.limit:
            return await error_response(503, "busy", "Server is busy, retry later")(scope, receive, send)
        self.active += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self.active -= 1
