import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from backend.retailers.toppreise import batch


class BatchTests(unittest.TestCase):
    def test_missing_mpn_and_blocked_lookup_stop_without_claiming_pending_products(self):
        rows = [
            {"product_id":1,"mpn":"ABC"},
            {"product_id":2,"mpn":None},
            {"product_id":3,"mpn":"DEF"},
        ]
        with patch.object(batch, "connect") as connect, patch.object(batch, "record_attempt") as record, patch.object(
            batch, "collect", side_effect=HTTPException(503, {"status":"blocked","message":"verification"})
        ) as collect:
            connect.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = rows
            report=batch.collect_mediamarkt()
        collect.assert_called_once_with(1)
        self.assertEqual(report["selected"],3)
        self.assertTrue(report["stopped"])
        self.assertEqual(report["not_attempted"],[3])
        self.assertEqual([r["status"] for r in report["results"]],["missing_mpn","blocked"])
        self.assertEqual(record.call_count,2)

    def test_success_keeps_offer_only_history_failure_visible(self):
        with patch.object(batch, "connect") as connect, patch.object(batch, "record_attempt") as record, patch.object(
            batch, "collect", return_value={"history_status":"fetch_error","snapshot_id":7,"history_error":"410 Gone"}
        ):
            connect.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = [
                {"product_id":1,"mpn":"ABC"}
            ]
            report=batch.collect_mediamarkt()
        self.assertFalse(report["stopped"])
        self.assertEqual(report["results"][0]["status"],"offers_only")
        record.assert_called_once_with(1,"offers_only","410 Gone")


if __name__ == "__main__":
    unittest.main()
