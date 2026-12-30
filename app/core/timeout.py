"""Answers 504 after the limit. Work already started is left to finish, never half cancelled."""
import asyncio

from app.core.errors import error_response

_running: set[asyncio.Task] = set()

class Timeout:
    def __init__(self, app, seconds: float):
        self.app, self.seconds = app, seconds

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        messages: list = []
        complete = asyncio.Event()

        async def hold(message):
            messages.append(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                complete.set()

        task = asyncio.create_task(self.app(scope, receive, hold))
        _running.add(task)
        task.add_done_callback(_running.discard)
        answered = asyncio.create_task(complete.wait())
        done, _ = await asyncio.wait({task, answered}, timeout=self.seconds, return_when=asyncio.FIRST_COMPLETED)
        answered.cancel()
        if not done:
            return await error_response(504, "timeout", "Request took too long")(scope, receive, send)
        if task.done():
            task.result()
        for message in messages:
            await send(message)  # the client is answered before background tasks finish
        await task
