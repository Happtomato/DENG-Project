"""HTTP lookup through Toppreise's public MPN search."""
import json
import time
from decimal import Decimal
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

from .parser import ORIGIN, candidates, normalize_mpn, parse_product, safe_url


class LookupError(RuntimeError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class ToppreiseClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "HSLU-DataEngineering-Project/1.0",
            "Accept-Language": "de-CH,de;q=0.9",
        })

    def close(self):
        self.session.close()

    def fetch(self, url):
        # Handle redirects explicitly to keep all requests on the expected host.
        for _ in range(5):
            time.sleep(1)
            response = self.session.get(safe_url(url), timeout=(5, 25), allow_redirects=False)
            if response.status_code in (403, 429):
                raise LookupError("blocked", f"Toppreise returned HTTP {response.status_code}")
            if response.is_redirect:
                url = safe_url(response.headers["Location"])
                continue
            response.raise_for_status()
            if len(response.content) > 8_000_000:
                raise LookupError("invalid_page", "Response is too large")
            soup = BeautifulSoup(response.text, "html.parser")
            title = soup.title.get_text(" ", strip=True).casefold() if soup.title else ""
            if any(text in title for text in ("kurze prüfung", "access denied", "just a moment", "captcha")):
                raise LookupError("blocked", "Toppreise returned a browser verification page")
            return response.text, response.url
        raise LookupError("invalid_page", "Too many redirects")

    def fetch_history(self, product):
        time.sleep(1)
        response = self.session.post(
            ORIGIN + "/plugins/product/pricechart",
            data={
                "pcspagdpi": str(product["toppreise_product_id"]),
                "pcspagdfdt": "0000-00-00",
                "pcspagdtd": "",
                "p_pc_ch": "",
                "lang": "de",
            },
            headers={"Referer": safe_url(product["url"])},
            timeout=(5, 25),
            allow_redirects=False,
        )
        if response.status_code in (403, 429):
            raise LookupError("blocked", f"Toppreise returned HTTP {response.status_code}")
        if response.is_redirect:
            raise LookupError("blocked", "Chart request redirected; verification may be required")
        response.raise_for_status()
        if len(response.content) > 8_000_000:
            raise LookupError("invalid_page", "Chart response is too large")
        title = BeautifulSoup(response.text[:10000], "html.parser").title
        if title and any(word in title.get_text().casefold()
                         for word in ("kurze prüfung", "access denied", "just a moment", "captcha")):
            raise LookupError("blocked", "Toppreise returned a browser verification page")
        try:
            return json.loads(response.text, parse_float=Decimal)
        except ValueError as error:
            raise LookupError("invalid_page", "Chart response is not JSON") from error

    def lookup(self, product):
        search = ORIGIN + "/produktsuche?" + urlencode({"q": product["mpn"]})
        html, url = self.fetch(search)
        urls = candidates(html, url)
        if len(urls) > 8:
            raise LookupError("ambiguous", "More than eight candidates; narrow the product selection")
        matches = []
        for candidate in urls:
            page, final = (html, url) if candidate == url else self.fetch(candidate)
            try:
                result = parse_product(page, final)
            except ValueError:
                continue
            if matches_product(product, result):
                matches.append((result, page))
        if not matches:
            raise LookupError("not_found", "No exact brand and MPN match")
        if len(matches) != 1:
            raise LookupError("ambiguous", "Multiple products have the same brand and MPN")
        return matches[0]


def matches_product(product, result):
    if normalize_mpn(product["mpn"]) != result["mpn"]:
        return False
    if product["brand"].strip().casefold() != (result["brand"] or "").strip().casefold():
        return False
    if product.get("ean") and result.get("ean"):
        return product["ean"].zfill(14) == str(result["ean"]).zfill(14)
    return True
