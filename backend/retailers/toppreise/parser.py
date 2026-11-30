"""Toppreise product HTML, parsed without executing scripts."""
import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

ORIGIN = "https://www.toppreise.ch"


def normalize_mpn(value):
    return (value or "").strip().upper()


def safe_url(value):
    url = urljoin(ORIGIN, value)
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "www.toppreise.ch":
        raise ValueError("Expected an HTTPS Toppreise URL")
    return url


def money(value):
    if value is None:
        return None
    text = re.sub(r"[’'\s]", "", str(value)).replace("CHF", "")
    try:
        result = Decimal(text)
    except InvalidOperation as error:
        raise ValueError("Invalid CHF amount") from error
    if not result.is_finite() or result < 0:
        raise ValueError("Invalid CHF amount")
    return str(result.quantize(Decimal("0.01")))


def json_objects(value):
    if isinstance(value, list):
        for item in value:
            yield from json_objects(item)
    elif isinstance(value, dict):
        yield value
        if "@graph" in value:
            yield from json_objects(value["@graph"])


def product_document(soup):
    for node in soup.select('script[type="application/ld+json"]'):
        try:
            document = json.loads(node.string or node.get_text())
        except ValueError:
            continue
        for item in json_objects(document):
            types = item.get("@type", [])
            if "Product" in (types if isinstance(types, list) else [types]):
                return item
    return None


def candidates(html, url):
    soup = BeautifulSoup(html, "html.parser")
    if product_document(soup):
        return [safe_url(url)]
    result = set()
    for link in soup.select('a[href*="/preisvergleich/"]'):
        candidate = safe_url(link["href"]).split("?")[0].split("#")[0]
        if re.search(r"-p\d+$", candidate):
            result.add(candidate)
    return sorted(result)


def parse_product(html, url):
    soup = BeautifulSoup(html, "html.parser")
    document = product_document(soup)
    if not document:
        raise ValueError("No Product JSON-LD in the page")
    canonical = safe_url(document.get("url") or url)
    match = re.search(r"-p(\d+)$", urlsplit(canonical).path)
    if not match or not document.get("mpn"):
        raise ValueError("Missing Toppreise product ID or manufacturer part number")
    brand = document.get("brand") or {}
    brand = brand.get("name") if isinstance(brand, dict) else brand
    offers = []
    seen = set()
    for node in soup.select(".Plugin_Offer[data-entity-id]"):
        offer_id = node["data-entity-id"]
        if offer_id in seen:
            continue
        seen.add(offer_id)
        shop = node.select_one('a[href*="/shops/"] img[alt]')
        name = node.select_one(".offer-name")
        price = node.select_one(".productPrice .Plugin_Price")
        total = node.select_one(".shippingPrice .Plugin_Price")
        availability = node.select_one(".AbstractTooltip_AvailabilityInformationTooltip")
        if not shop or not name or not price:
            raise ValueError(f"Incomplete offer {offer_id}; refusing partial import")
        amount = money(price.get_text(strip=True))
        delivered = money(total.get_text(strip=True)) if total else None
        shipping = None
        if delivered is not None and Decimal(delivered) >= Decimal(amount):
            shipping = money(Decimal(delivered) - Decimal(amount))
        offers.append({
            "offer_id": offer_id,
            "dealer_id": node.get("data-dealer-id"),
            "dealer": shop["alt"],
            "title": re.sub(r"\s+", " ", name.get_text(" ", strip=True)),
            "offer_url": safe_url(node.get("data-link") or name["href"]),
            "price_chf": amount,
            "total_chf": delivered,
            "shipping_chf": shipping,
            "availability": availability.get("title") if availability else None,
            "condition": "used" if "secondhand" in " ".join(node.get("class", [])).lower()
                or node.find_parent(id="used") is not None
                or re.search(r"Zustand:|gebraucht|refurbished", name.get_text(), re.I) else "new",
        })
    aggregate = document.get("offers") or {}
    chart = soup.select_one("[data-ajax-form-url*='/plugins/product/pricechart?']")
    return {
        "toppreise_product_id": int(match[1]),
        "url": canonical,
        "mpn": normalize_mpn(document["mpn"]),
        "brand": brand,
        "name": document.get("name"),
        "ean": next((document[key] for key in ("gtin13", "gtin12", "gtin14", "gtin") if document.get(key)), None),
        "currency": aggregate.get("priceCurrency"),
        "lowest_price_chf": money(aggregate.get("lowPrice")),
        "offers": offers,
        "history_status": "not_loaded" if chart else "not_advertised",
        "history_url": safe_url(chart["data-ajax-form-url"]) if chart else None,
    }
