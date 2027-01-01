"""A family that has an older Mementa learns that there is a newer one."""
import importlib.util, pathlib, re, time, unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('command', ROOT / 'mementa.py'); command = importlib.util.module_from_spec(spec); spec.loader.exec_module(command)


class Version(unittest.TestCase):
    def test_says_its_day_and_when_it_is_old(self):
        day = (ROOT / 'VERSION').read_text().strip(); at = time.mktime(time.strptime(day, '%Y-%m-%d'))
        with mock.patch.object(command.time, 'time', lambda: at + 10 * 86400): self.assertEqual(command.version(), f'Mementa of {day}.')
        with mock.patch.object(command.time, 'time', lambda: at + 100 * 86400): self.assertIn('more than three months', command.version())
        with mock.patch('builtins.open', side_effect=OSError): self.assertIn('no date', command.version())

    def test_the_start_page_names_this_version(self):
        day = (ROOT / 'VERSION').read_text().strip(); text = (ROOT / 'START.md').read_text('utf-8')
        self.assertEqual(re.search(r'a date before (\d{4}-\d\d-\d\d)', text)[1], day)


if __name__ == '__main__': unittest.main()
