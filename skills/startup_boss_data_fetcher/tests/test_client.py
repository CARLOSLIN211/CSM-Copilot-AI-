import os
import unittest
from unittest.mock import patch

from skills.startup_boss_data_fetcher.config import BossAPIConfig
from skills.startup_boss_data_fetcher.client import BossAPIError


class TestClientConfig(unittest.TestCase):
    def test_boss_auth_error_when_env_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(BossAPIError) as ctx:
                BossAPIConfig.from_env()
        self.assertEqual(ctx.exception.code, "BOSS_AUTH_ERROR")

    def test_config_from_env(self):
        with patch.dict(
            os.environ,
            {
                "BOSS_API_BASE_URL": "https://boss.example",
                "BOSS_API_TOKEN": "token",
                "BOSS_API_TIMEOUT": "3",
                "BOSS_API_RETRY_COUNT": "1",
            },
            clear=True,
        ):
            config = BossAPIConfig.from_env()
        self.assertEqual(config.base_url, "https://boss.example")
        self.assertEqual(config.timeout, 3.0)
        self.assertEqual(config.retry_count, 1)


if __name__ == "__main__":
    unittest.main()
