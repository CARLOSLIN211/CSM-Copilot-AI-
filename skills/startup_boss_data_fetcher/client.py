"""BOSS API Client：封装鉴权、请求、超时、重试和错误处理。"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)


class BossAPIError(Exception):
    """BOSS 接口异常。"""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class BossAPIClient:
    """轻量 BOSS API Client。"""

    def __init__(self, config=None):
        from .config import BossAPIConfig

        self.config = config or BossAPIConfig.from_env()

    def endpoint(self, module: str) -> str:
        return self.config.endpoints[module]

    def get(self, module: str, params: dict[str, Any] | None = None) -> Any:
        return self.request("GET", self.endpoint(module), params=params)

    def post(self, module: str, payload: dict[str, Any] | None = None) -> Any:
        return self.request("POST", self.endpoint(module), payload=payload)

    def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        url = f"{self.config.base_url}{path}"
        if params:
            query = urllib.parse.urlencode(
                {k: v for k, v in params.items() if v is not None}
            )
            url = f"{url}?{query}"
        body = None
        headers = {
            "Authorization": f"Bearer {self.config.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")

        last_error: BossAPIError | None = None
        for attempt in range(self.config.retry_count + 1):
            try:
                req = urllib.request.Request(
                    url, data=body, headers=headers, method=method.upper()
                )
                with urllib.request.urlopen(req, timeout=self.config.timeout) as resp:  # noqa: S310 - URL 来源于配置
                    content = resp.read().decode("utf-8")
                    if not content:
                        raise BossAPIError(
                            "BOSS_EMPTY_RESPONSE", "BOSS API returned empty response."
                        )
                    try:
                        return json.loads(content)
                    except json.JSONDecodeError as exc:
                        raise BossAPIError(
                            "BOSS_RESPONSE_SCHEMA_ERROR",
                            "BOSS API returned invalid JSON.",
                        ) from exc
            except urllib.error.HTTPError as exc:
                code = "BOSS_AUTH_ERROR" if exc.code in {401, 403} else "BOSS_API_ERROR"
                last_error = BossAPIError(
                    code, f"BOSS API HTTP error: {exc.code}.", {"path": path}
                )
                if code == "BOSS_AUTH_ERROR":
                    break
            except TimeoutError as exc:
                last_error = BossAPIError(
                    "BOSS_API_TIMEOUT", "BOSS API timeout.", {"path": path}
                )
            except urllib.error.URLError as exc:
                reason = getattr(exc, "reason", "")
                code = (
                    "BOSS_API_TIMEOUT"
                    if isinstance(reason, TimeoutError)
                    else "BOSS_API_ERROR"
                )
                last_error = BossAPIError(
                    code, f"BOSS API request failed: {reason}.", {"path": path}
                )
            if attempt < self.config.retry_count:
                time.sleep(min(0.2 * (attempt + 1), 1.0))
        token_tail = self.config.token[-4:] if self.config.token else ""
        logger.warning(
            "BOSS request failed path=%s token_tail=****%s", path, token_tail
        )
        raise last_error or BossAPIError("BOSS_API_ERROR", "BOSS API request failed.")
