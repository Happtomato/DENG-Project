import json
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from google.api_core.exceptions import NotFound
from backend.cloud import daily as module

CFG = dict(project='deng-pc-components', project_number='897052231351',
           bucket='deng-pc-components-deng-raw', warehouse_dataset='review_dataset')


class DailyFailureTests(unittest.TestCase):
    def test_removed_product_keeps_successful_capture_and_reports_partial_run(self):
        selected = [SimpleNamespace(sku=str(i), category='ssd', brand='SAMSUNG', mpn='MPN',
                     product_url=f'https://www.mediamarkt.ch/de/product/_ssd-{i}.html',
                     retailer_product_id=i) for i in (1, 2)]
        bucket = MagicMock()
        bucket.blob.return_value.exists.return_value = False
        client = MagicMock()
        client.get_html.side_effect = [('<html>saved</html>', selected[0].product_url),
                                      module.media.FetchError('HTTP 410', 410)]
        with patch.object(module, 'verified_bucket', return_value=bucket), \
             patch.object(module.bigquery, 'Client') as warehouse, \
             patch.object(module.media, 'Client', return_value=client), \
             patch.object(module, 'get_run_logger'):
            warehouse.return_value.query.return_value.result.return_value = selected
            from datetime import datetime
            from zoneinfo import ZoneInfo
            day = datetime.now(ZoneInfo('Europe/Zurich')).date().isoformat()
            result = module.capture.fn(CFG, day)
        self.assertEqual([r['sku'] for r in result['captures']], ['1'])
        self.assertEqual(result['errors'][0]['sku'], '2')
        bucket.blob.return_value.upload_from_string.assert_called_once()
        client.close.assert_called_once()

    def test_missing_replay_object_does_not_discard_other_valid_observations(self):
        selected = [dict(sku=str(i), retailer_product_id=i, brand='SAMSUNG', mpn='MPN',
                    uri=f'gs://raw/{i}.json') for i in (1, 2)]
        bucket = MagicMock()
        bucket.blob.return_value.download_as_bytes.side_effect = [b'{}', NotFound('Missing capture')]
        validated = dict(sku='1', brand='SAMSUNG', mpn='MPN', price_chf='100',
                         observed_at='2026-11-30T09:00:00Z', raw_sha256='a'*64,
                         source_url='https://www.mediamarkt.ch/de/product/_ssd-1.html',
                         raw_uri=selected[0]['uri'], seller_name=None, availability=None)
        with patch.object(module, 'verified_bucket', return_value=bucket), \
             patch.object(module, 'observation', return_value=validated), \
             patch.object(module.bigquery, 'Client') as warehouse, \
             patch.object(module, 'get_run_logger'):
            with self.assertRaisesRegex(RuntimeError, '1 selected captures failed'):
                module.publish.fn(CFG, '2026-11-30', selected)
        warehouse.return_value.query.return_value.result.assert_called_once()
        payload = warehouse.return_value.query.call_args.kwargs['job_config'].query_parameters[0].value
        self.assertEqual(len(json.loads(payload)), 1)

class ManifestProcessingTests(unittest.TestCase):
    def test_cloud_manifest_mode_never_calls_source_collection(self):
        from contextlib import nullcontext
        targets = [dict(sku='1', retailer_product_id=1, brand='SAMSUNG', mpn='MPN', uri='gs://raw/1.json')]
        bucket = MagicMock()
        bucket.blob.return_value.download_as_bytes.return_value = json.dumps(
            dict(day='2026-11-30', captures=targets, errors=[])).encode()
        with patch.object(module, 'read_config', return_value=CFG), \
             patch.object(module, 'daily_lease', return_value=nullcontext()), \
             patch.object(module, 'verified_bucket', return_value=bucket), \
             patch.object(module, 'capture') as capture, \
             patch.object(module, 'publish') as publish:
            module.daily.fn(None, replay_day='2026-11-30', use_manifest=True)
        capture.assert_not_called()
        publish.assert_called_once_with(CFG, '2026-11-30', targets)

    def test_partial_manifest_publishes_successes_then_reports_source_errors(self):
        from contextlib import nullcontext
        targets = [dict(sku='1', retailer_product_id=1, brand='SAMSUNG', mpn='MPN', uri='gs://raw/1.json')]
        bucket = MagicMock()
        bucket.blob.return_value.download_as_bytes.return_value = json.dumps(
            dict(day='2026-11-30', captures=targets, errors=[dict(sku='2', error='HTTP 410')])).encode()
        with patch.object(module, 'read_config', return_value=CFG), \
             patch.object(module, 'daily_lease', return_value=nullcontext()), \
             patch.object(module, 'verified_bucket', return_value=bucket), \
             patch.object(module, 'capture') as capture, \
             patch.object(module, 'publish') as publish:
            with self.assertRaisesRegex(RuntimeError, 'Partial source capture'):
                module.daily.fn(None, replay_day='2026-11-30', use_manifest=True)
        capture.assert_not_called()
        publish.assert_called_once()


if __name__ == '__main__':
    unittest.main()
