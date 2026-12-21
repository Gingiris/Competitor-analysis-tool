import os
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from modules import social, web_search


class TwitterDetectionTests(IsolatedAsyncioTestCase):
    async def check_handles(self, response, handle=None, followers=None):
        with (
            patch.dict(os.environ, {"TWITTERAPI_IO_KEY": "test-only"}),
            patch.object(httpx.AsyncClient, "get", return_value=response) as get,
            patch.object(web_search, "brave_find_twitter", return_value=handle) as find,
            patch.object(social, "_brave_twitter_followers", return_value=followers),
        ):
            result = await social._deep_twitter_caravo("demo", "Demo")
        return result, get.await_count, find.await_count

    async def test_shutdown_is_not_evidence_of_a_missing_account(self):
        gone = httpx.Response(410, json={"code": "service_discontinued"})
        result, probes, searches = await self.check_handles(gone)
        self.assertEqual(result["api_status"], "api_error")
        self.assertFalse(result["detected"])
        self.assertNotIn("充值", result["key_posts_framework"]["note"])
        self.assertEqual((probes, searches), (1, 1))

    async def test_brave_estimate_survives_shutdown(self):
        gone = httpx.Response(410, json={"code": "service_discontinued"})
        result, probes, searches = await self.check_handles(gone, "demo_handle", 123)
        self.assertEqual(result["api_status"], "brave_fallback")
        self.assertEqual(result["handle"], "@demo_handle")
        self.assertEqual(result["followers"], 123)
        self.assertIn("停服", result["note"])
        self.assertEqual((probes, searches), (1, 1))

    async def test_account_specific_misses_do_not_end_the_search(self):
        for response in [httpx.Response(404), httpx.Response(410, json={"code": "deleted"})]:
            with self.subTest(status=response.status_code):
                result, probes, _ = await self.check_handles(response)
                self.assertEqual(result["api_status"], "not_found")
                self.assertEqual(probes, 5)
