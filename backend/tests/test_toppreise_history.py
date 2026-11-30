import json
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

from backend.retailers.toppreise.client import ToppreiseClient

from backend.retailers.toppreise.history import parse_history


class HistoryTests(unittest.TestCase):
    def test_supplied_series_retain_time_and_precision(self):
        chart = json.loads((Path(__file__).parent / "fixtures/toppreise/history.json").read_text(),
                           parse_float=Decimal)
        digest, canonical, points = parse_history(chart)
        self.assertEqual([len(series) for series in canonical], [387, 387])
        self.assertEqual(len(points), 774)
        self.assertEqual(points[0][1].isoformat(), "2025-10-28T11:00:00+00:00")
        self.assertEqual(points[0][2], Decimal("3592.00"))
        self.assertEqual(points[-1][2], Decimal("8005.58"))
        self.assertEqual(parse_history([list(reversed(s)) for s in chart])[0], digest)

    def test_post_uses_verified_product_id_and_browser_form_fields(self):
        client = ToppreiseClient()
        try:
            response = Mock(status_code=200, is_redirect=False,
                            content=b"[[[1761649200000, 12.30]]]",
                            text="[[[1761649200000, 12.30]]]")
            with patch.object(client.session, "post", return_value=response) as post, patch(
                "backend.retailers.toppreise.client.time.sleep"
            ):
                result = client.fetch_history({
                    "toppreise_product_id": 123456,
                    "url": "https://www.toppreise.ch/preisvergleich/Test-p123456"
                })
                self.assertEqual(result[0][0][1], Decimal("12.30"))
                self.assertEqual(post.call_args.kwargs["data"], {
                    "pcspagdpi": "123456", "pcspagdfdt": "0000-00-00",
                    "pcspagdtd": "", "p_pc_ch": "", "lang": "de"
                })
        finally:
            client.close()

    def test_missing_value_and_invalid_data(self):
        timestamp = 1761649200000
        self.assertIsNone(parse_history([[[timestamp, None]]])[2][0][2])
        invalid = [
            [], [[]], [[[timestamp, -1]]], [[[timestamp, True]]],
            [[[timestamp, float("nan")]]], [[[timestamp, 1.234]]],
            [[[timestamp, 1], [timestamp, 2]]], [[[True, 1]]], [[[1000, 1]]],
        ]
        for chart in invalid:
            with self.subTest(chart=chart), self.assertRaises(ValueError):
                parse_history(chart)


if __name__ == "__main__":
    unittest.main()
