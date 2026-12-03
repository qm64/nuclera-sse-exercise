from starlette import status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api import error_response
from app.validation import Rule, RuleViolation


class BodySizeLimitMiddleware:
    """Reject request bodies larger than `max_bytes` with a 413 in the API error shape."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        too_large_response = error_response(
            status.HTTP_413_CONTENT_TOO_LARGE,
            [RuleViolation(Rule.BODY_TOO_LARGE, f"Request body is larger than {self.max_bytes} bytes")],
        )

        # A client can state a false length, so this only gives an early exit.
        # The byte count below is the real check.
        if self._declared_length(scope) > self.max_bytes:
            await too_large_response(scope, receive, send)
            return

        received_bytes = 0
        limit_exceeded = False
        response_started = False

        async def counting_receive() -> Message:
            nonlocal received_bytes, limit_exceeded
            if limit_exceeded:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self.max_bytes:
                    # Tell the inner app the body stopped, so it does not wait for more data.
                    limit_exceeded = True
                    return {"type": "http.disconnect"}
            return message

        async def guarded_send(message: Message) -> None:
            nonlocal response_started
            # The inner app may turn the stopped body into its own error response.
            # Drop it, so the client gets only the 413.
            if limit_exceeded:
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except Exception:
            # The inner app can fail because the body stopped. Hide only that failure.
            if not limit_exceeded:
                raise

        # If the response already started, the status line is sent and cannot change.
        if limit_exceeded and not response_started:
            await too_large_response(scope, receive, send)

    @staticmethod
    def _declared_length(scope: Scope) -> int:
        for name, value in scope["headers"]:
            if name == b"content-length":
                try:
                    return int(value)
                except ValueError:
                    return 0  # The server rejects a bad header; the byte count still protects us.
        return 0
