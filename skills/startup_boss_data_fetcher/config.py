"""BOSS API 配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


BOSS_API_ENDPOINTS = {
    "customer_profile": "/api/customer/profile",
    "account_usage": "/api/rpa/account-usage",
    "rpa_runtime_metrics": "/api/rpa/runtime-metrics",
    "application_metrics": "/api/rpa/application-metrics",
    "robot_resource_score": "/api/rpa/robot-resource-score",
    "customer_journey": "/api/customer/journey",
}


@dataclass(frozen=True)
class BossAPIConfig:
    """BOSS API 运行配置。"""

    base_url: str
    token: str
    timeout: float = 10.0
    retry_count: int = 2
    endpoints: dict[str, str] = field(default_factory=lambda: dict(BOSS_API_ENDPOINTS))

    @classmethod
    def from_env(cls) -> "BossAPIConfig":
        """从环境变量读取配置，不在代码中硬编码密钥。"""
        base_url = os.getenv("BOSS_API_BASE_URL", "").strip()
        token = os.getenv("BOSS_API_TOKEN", "").strip()
        if not base_url or not token:
            from .client import BossAPIError

            raise BossAPIError(
                code="BOSS_AUTH_ERROR",
                message="Missing BOSS_API_BASE_URL or BOSS_API_TOKEN.",
            )
        timeout = float(os.getenv("BOSS_API_TIMEOUT", "10") or 10)
        retry_count = int(os.getenv("BOSS_API_RETRY_COUNT", "2") or 2)
        return cls(
            base_url=base_url.rstrip("/"),
            token=token,
            timeout=timeout,
            retry_count=retry_count,
        )
