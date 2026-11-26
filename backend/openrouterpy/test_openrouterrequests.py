import unittest
from unittest.mock import Mock, patch

import requests

from backend.openrouterpy import OpenRouterRequests


class OpenRouterRequestTests(unittest.TestCase):
    def test_response_with_metrics_returns_latency_and_total_token_usage(self):
        http_response = Mock()
        http_response.json.return_value = {
            "choices": [{"message": {"content": "hello"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }

        with (
            patch.object(OpenRouterRequests.requests, "post", return_value=http_response),
            patch.object(OpenRouterRequests.time, "perf_counter_ns", side_effect=[0, 25_000_000]),
        ):
            result = OpenRouterRequests.response_with_metrics("test")

        self.assertEqual(result.content, "hello")
        self.assertEqual(result.latency_ms, 25)
        self.assertEqual(result.token_use, 15)
        self.assertEqual(result.created_at.tzinfo, OpenRouterRequests.datetime.timezone.utc)

    def test_response_with_metrics_omits_token_usage_when_not_returned(self):
        http_response = Mock()
        http_response.json.return_value = {
            "choices": [{"message": {"content": "hello"}}],
        }

        with (
            patch.object(OpenRouterRequests.requests, "post", return_value=http_response),
            patch.object(OpenRouterRequests.time, "perf_counter_ns", side_effect=[0, 1_000_000]),
        ):
            result = OpenRouterRequests.response_with_metrics("test")

        self.assertIsNone(result.token_use)

    def test_failed_request_preserves_elapsed_latency(self):
        with (
            patch.object(
                OpenRouterRequests.requests,
                "post",
                side_effect=requests.Timeout("request timed out"),
            ),
            patch.object(OpenRouterRequests.time, "perf_counter_ns", side_effect=[0, 8_000_000]),
        ):
            with self.assertRaises(OpenRouterRequests.OpenRouterAPIError) as raised:
                OpenRouterRequests.response_with_metrics("test")

        self.assertEqual(raised.exception.latency_ms, 8)
        self.assertIsNone(raised.exception.token_use)
        self.assertEqual(
            raised.exception.created_at.tzinfo,
            OpenRouterRequests.datetime.timezone.utc,
        )


if __name__ == "__main__":
    unittest.main()
