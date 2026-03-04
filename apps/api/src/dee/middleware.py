"""Rate limiting middleware."""

import time
from collections import defaultdict
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from dee.config import get_settings

settings = get_settings()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware using token bucket algorithm."""
    
    def __init__(self, app, requests_per_minute: int = None):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute or settings.rate_limit_per_minute
        self.window = 60  # seconds
        self.buckets = defaultdict(lambda: {"tokens": self.requests_per_minute, "last_update": time.time()})
    
    def _refill_bucket(self, key: str):
        """Refill the token bucket."""
        now = time.time()
        bucket = self.buckets[key]
        
        # Calculate tokens to add
        elapsed = now - bucket["last_update"]
        tokens_to_add = (elapsed / self.window) * self.requests_per_minute
        
        bucket["tokens"] = min(self.requests_per_minute, bucket["tokens"] + tokens_to_add)
        bucket["last_update"] = now
    
    def _consume_token(self, key: str) -> bool:
        """Try to consume a token."""
        self._refill_bucket(key)
        
        if self.buckets[key]["tokens"] >= 1:
            self.buckets[key]["tokens"] -= 1
            return True
        return False
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
        
        # Get client identifier
        client_id = request.client.host if request.client else "unknown"
        
        # Check rate limit
        if not self._consume_token(client_id):
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Rate limit exceeded",
                    "code": "rate_limit_exceeded",
                    "retry_after": self.window,
                },
                headers={"Retry-After": str(self.window)},
            )
        
        response = await call_next(request)
        
        # Add rate limit headers
        remaining = max(0, int(self.buckets[client_id]["tokens"]))
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        
        return response
