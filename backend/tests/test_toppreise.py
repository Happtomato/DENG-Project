"""Saved reference HTML and isolated API storage checks."""
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.retailers.toppreise import api
from backend.retailers.toppreise.client import LookupError, ToppreiseClient, matches_product
from backend.retailers.toppreise.parser import candidates, parse_product

HTML = (Path(__file__).parent / "fixtures/toppreise/product.html").read_text()
URL = "https://www.toppreise.ch/preisvergleich/Komplettsysteme/NVIDIA-DGX-Spark-Founders-Edition-Nvidia-GB10-10x-p825126"


class ToppreiseTests(unittest.TestCase):
    def test_reference_product_offers_shipping_and_used(self):
        product = parse_product(HTML, URL)
        self.assertEqual(product["mpn"], "940-54242-0005-000")
        self.assertEqual(product["brand"], "NVIDIA")
        self.assertEqual(len(product["offers"]), 8)
        self.assertEqual(product["offers"][0]["dealer"], "senetic.ch")
        self.assertEqual(product["offers"][0]["price_chf"], "7954.05")
        self.assertEqual(product["offers"][0]["shipping_chf"], "60.48")
        self.assertEqual(product["offers"][-1]["condition"], "used")
        self.assertEqual(product["history_status"], "not_loaded")

    def test_exact_identity_checks_mpn_brand_and_ean(self):
        result = parse_product(HTML, URL)
        product = {"brand": "nvidia", "mpn": result["mpn"], "ean": "0810152850282"}
        self.assertTrue(matches_product(product, result))
        self.assertFalse(matches_product({**product, "mpn": "DIFFERENT"}, result))
        self.assertFalse(matches_product({**product, "brand": "ASUS"}, result))
        self.assertFalse(matches_product({**product, "ean": "1234567890123"}, result))

    def test_search_and_direct_product_redirect(self):
        self.assertEqual(candidates(HTML, URL), [URL])
        search = f'<a href="{URL}?foo=1">one</a><a href="{URL}">duplicate</a>'
        self.assertEqual(candidates(search, "https://www.toppreise.ch/produktsuche?q=ABC"), [URL])

    def test_browser_verification_with_http_200_is_blocked(self):
        client = ToppreiseClient()
        response = Mock(status_code=200, is_redirect=False,
                        content=b"<title>Kurze Pruefung</title>",
                        text="<html><title>Kurze Prüfung</title></html>")
        try:
            with patch.object(client.session, "get", return_value=response), patch(
                "backend.retailers.toppreise.client.time.sleep"
            ):
                with self.assertRaises(LookupError) as error:
                    client.fetch("https://www.toppreise.ch/produktsuche?q=ABC")
                self.assertEqual(error.exception.status, "blocked")
        finally:
            client.close()

    def test_ambiguous_and_blocked_search_never_return_first_product(self):
        client = ToppreiseClient()
        try:
            with patch.object(client, "fetch", return_value=(HTML, URL)):
                with self.assertRaises(LookupError) as error:
                    client.lookup({"mpn": "OTHER", "brand": "NVIDIA"})
                self.assertEqual(error.exception.status, "not_found")
        finally:
            client.close()
        with TestClient(api.app) as http, patch.object(api, "connect") as db:
            db.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = {
                "product_id": 1, "brand": "NVIDIA", "mpn": "ABC", "category": "GPU"
            }
            with patch.object(ToppreiseClient, "lookup", side_effect=LookupError("blocked", "HTTP 403")):
                response = http.post("/products/1/collect")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
