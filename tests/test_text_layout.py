import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from text_layout import wrap_ui


class LayoutTests(unittest.TestCase):
    def test_warning_keeps_words_and_card_name_whole(self):
        original = 'Do not switch off the console or insert or remove the memory card (PS2).'
        self.assertEqual(wrap_ui(original),
                         'Do not switch off the console\nor insert or remove\nthe memory card (PS2).')

    def test_slot_name_is_not_split(self):
        result = wrap_ui('Checking memory card (PS2) in MEMORY CARD slot 1.')
        self.assertEqual(result, 'Checking memory card (PS2)\nin MEMORY CARD slot 1.')

    def test_commands_blank_lines_and_content_preserved(self):
        original = 'At least <mn>KB is required to save system data for "Zettai Zetsumei Toshi 2".\n\nContinue?'
        result = wrap_ui(original)
        self.assertEqual(' '.join(original.split()), ' '.join(result.split()))
        self.assertIn('<mn>KB', result)
        self.assertIn('"Zettai Zetsumei Toshi 2".', result)
        self.assertIn('\n\nContinue?', result)

    def test_title_ellipsis_remains_attached(self):
        original = 'Loading system data for "Zettai Zetsumei Toshi 2"...'
        result = wrap_ui(original)
        self.assertIn('"Zettai Zetsumei Toshi 2"...', result)
        self.assertEqual(' '.join(original.split()), ' '.join(result.split()))


if __name__ == '__main__':
    unittest.main()
