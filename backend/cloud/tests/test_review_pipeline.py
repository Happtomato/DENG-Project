from contextlib import nullcontext
import unittest
from unittest.mock import MagicMock, patch

from backend.cloud import daily, review_pipeline, verify_warehouse


class ReviewerIsolationTests(unittest.TestCase):
    def test_sandbox_replaces_production_write_targets(self):
        cfg = dict(project='deng-pc-components', bucket='production-raw',
                   warehouse_dataset='production_warehouse', project_number='897052231351')
        isolated = review_pipeline.sandbox_config(cfg)
        self.assertEqual(isolated['warehouse_dataset'], 'deng_review_hs26')
        self.assertEqual(isolated['bucket'], 'deng-pc-components-deng-review')
        self.assertEqual(cfg['bucket'], 'production-raw')
        with self.assertRaises(ValueError):
            review_pipeline.sandbox_config({**cfg,'project':'another-project'})

    def test_changed_rerun_output_fails_review(self):
        cfg = dict(project='deng-pc-components', bucket='production-raw',
                   warehouse_dataset='production_warehouse', project_number='897052231351')
        with patch.object(review_pipeline,'read_config',return_value=cfg), \
             patch.object(review_pipeline,'prepare',return_value=review_pipeline.sandbox_config(cfg)), \
             patch.object(review_pipeline,'copy_archived_day',return_value=19), \
             patch.object(review_pipeline,'daily') as transform, \
             patch.object(review_pipeline,'metrics',side_effect=[
                 dict(observations=19,invalid_prices=0,duplicates=0),
                 dict(observations=20,invalid_prices=0,duplicates=1)]):
            with self.assertRaisesRegex(RuntimeError,'Rerun or data-quality'):
                review_pipeline.review.fn('example.json')
        self.assertEqual(transform.call_count,2)
        self.assertTrue(all(call.args[0]['warehouse_dataset']=='deng_review_hs26'
                            for call in transform.call_args_list))

    def test_warehouse_verification_rejects_unsafe_dataset_before_query(self):
        with patch.object(verify_warehouse.bigquery,'Client') as client:
            with self.assertRaises(ValueError):
                verify_warehouse.verify(dict(project='deng-pc-components',warehouse_dataset='bad` sql'))
        client.assert_not_called()

    def test_partial_manifest_never_becomes_success_even_after_valid_rows_publish(self):
        cfg = dict(project='deng-pc-components',project_number='897052231351',
                   bucket='deng-pc-components-deng-review',warehouse_dataset='deng_review_hs26')
        with patch.object(daily,'daily_lease',return_value=nullcontext()), \
             patch.object(daily,'verified_bucket') as bucket, \
             patch.object(daily,'publish') as publish:
            bucket.return_value.blob.return_value.download_as_bytes.return_value = (
                b'{"day":"2026-11-30","captures":[],"errors":[{"sku":"missing"}]}')
            with self.assertRaisesRegex(RuntimeError,'Partial source capture'):
                daily.daily.fn(cfg,replay_day='2026-11-30',use_manifest=True)
        publish.assert_called_once()
