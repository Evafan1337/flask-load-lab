import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('jmeter_runner', Path(__file__).resolve().parents[1] / 'scripts/run_profile.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RunnerTest(unittest.TestCase):
    def test_csv_utf8_bom_unicode_path_and_overrides(self):
        with tempfile.TemporaryDirectory(prefix='учебный каталог ') as directory:
            directory = Path(directory)
            plan = directory / 'план.jmx'
            plan.write_text('<jmeterTestPlan/>', encoding='utf-8')
            profile = directory / 'профиль.csv'
            with profile.open('w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['case', 'operations_per_hour', 'duration_seconds', 'jmx_path'])
                writer.writerow(['UC03', '5400', '20', str(plan)])
            name, rate, duration, actual = runner.read_profile(profile, 2, 7)[0]
            self.assertEqual((name, rate, duration, actual), ('UC03', 3.0, 7, plan))

    def test_invalid_data_and_jtl(self):
        for value in ['0', '-1', 'nan', 'inf', 'bad']:
            with self.assertRaises(ValueError):
                runner.positive_number(value, 'rate')
        with tempfile.TemporaryDirectory() as directory:
            results = Path(directory) / 'ответ.jtl'
            results.write_text('success,label\ntrue,Нагрузка\n', encoding='utf-8')
            self.assertTrue(runner.successful_samples(results))
            results.write_text('success,label\nfalse,Ошибка\n', encoding='utf-8')
            self.assertFalse(runner.successful_samples(results))


if __name__ == '__main__':
    unittest.main()
