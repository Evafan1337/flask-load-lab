import importlib.util
from pathlib import Path
import tempfile
import time
import unittest

spec = importlib.util.spec_from_file_location('lab_monitor', Path(__file__).resolve().parents[1] / 'monitor/server.py')
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


class MonitorTest(unittest.TestCase):
    def test_reads_incrementally_and_ignores_partial_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            reports = Path(directory)
            reader = monitor.Reader(reports)
            self.assertEqual(reader.snapshot()['status'], 'waiting')
            run = reports / 'profile-20260101'
            case = run / 'catalog'
            case.mkdir(parents=True)
            (run / 'profile.tsv').touch()
            (run / '.running').touch()
            results = case / 'results.jtl'
            now = int(time.time() * 1000)
            results.write_text(f'timeStamp,elapsed,success\n{now},20,true\n{now},30,', encoding='utf-8')
            result = reader.snapshot()
            self.assertEqual(result['status'], 'running')
            self.assertEqual(result['cases'][0]['total'], 1)
            self.assertEqual(reader.snapshot()['cases'][0]['total'], 1)
            with results.open('a', encoding='utf-8') as stream:
                stream.write('false\n')
            result = reader.snapshot()
            self.assertEqual(result['cases'][0]['total'], 2)
            self.assertEqual(result['cases'][0]['errors'], 1)
            self.assertEqual(result['cases'][0]['mean_ms'], 25)
            (run / '.running').unlink()
            (run / '.failed').touch()
            self.assertEqual(reader.snapshot()['status'], 'failed')

    def test_selects_latest_from_normal_and_jenkins_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            normal = root / 'reports' / 'profile-20260101T000000Z-a'
            jenkins = root / 'logs' / 'jenkins' / 'load-test' / '4' / 'profile-20260102T000000Z-b'
            for run in (normal, jenkins):
                run.mkdir(parents=True)
                (run / 'profile.tsv').touch()
                (run / '.success').touch()
            reader = monitor.Reader([root / 'reports', root / 'logs'])
            self.assertEqual(reader.snapshot()['run'], jenkins.name)


if __name__ == '__main__':
    unittest.main()
