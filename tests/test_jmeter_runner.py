import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('jmeter_runner', Path(__file__).resolve().parents[1] / 'scripts/run_profile.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RunnerTest(unittest.TestCase):
    def test_profile_and_uc_plans(self):
        self.assertEqual(runner.validated_profile('smoke'), 'smoke')
        with self.assertRaises(ValueError):
            runner.validated_profile('load')
        names = [name for name, _ in runner.uc_plans()]
        self.assertEqual(names, ['UC01', 'UC02', 'UC03', 'UC04', 'UC05'])
        for name, plan in runner.uc_plans():
            text = plan.read_text(encoding='utf-8')
            self.assertIn('testname="Smoke"', text)
            self.assertIn('testname="Стабильность"', text)
            self.assertIn('testname="Максперф"', text)
            self.assertIn('TransactionController', text)
            self.assertIn('testname="Summary Report"', text)
            self.assertIn('testname="Aggregate Report"', text)
            self.assertIn('testname="Response Time Graph"', text)
            self.assertNotIn('SwitchController', text)
            if name == 'UC05':
                self.assertIn('lab.jmeter.PacingTimer', text)
            else:
                self.assertNotIn('lab.jmeter.PacingTimer', text)
                self.assertIn('ConstantThroughputTimer', text)
        profile = (Path(__file__).resolve().parents[1] / 'jmeter' / 'load-profile.csv').read_text(encoding='utf-8')
        self.assertIn('case,requests_per_hour', profile)
        self.assertIn('UC01,21600', profile)

    def test_invalid_numbers_and_jtl(self):
        for value in ['0', '-1', 'nan', 'inf', 'bad']:
            with self.assertRaises(ValueError):
                runner.positive_number(value, 'rate')
        self.assertEqual(runner.bounded_integer('0', 'ramp', 10, 0), 0)
        with self.assertRaises(ValueError):
            runner.bounded_integer('0', 'steps', 10)
        with tempfile_jtl('success,label\ntrue,Нагрузка\n') as results:
            self.assertTrue(runner.successful_samples(results))
        with tempfile_jtl('success,label\nfalse,Ошибка\n') as results:
            self.assertFalse(runner.successful_samples(results))


class tempfile_jtl:
    def __init__(self, text):
        self.text = text

    def __enter__(self):
        import tempfile
        self.directory = tempfile.TemporaryDirectory()
        path = Path(self.directory.name) / 'ответ.jtl'
        path.write_text(self.text, encoding='utf-8')
        return path

    def __exit__(self, *_):
        self.directory.cleanup()


if __name__ == '__main__':
    unittest.main()
