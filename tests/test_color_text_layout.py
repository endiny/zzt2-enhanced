"""Color control bytes must not consume display columns or change text."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from text_layout import color_visible_length, wrap_colored


class ColorLayoutTests(unittest.TestCase):
    def test_cart_instruction_fits_two_lines_without_rewording(self):
        text = '[C,5]Stand in front of the cart and press the Action button ([C,4]Circle[C,5]) to grab it.'
        result = wrap_colored(text, 39, 2)
        self.assertEqual(result, '[C,5]Stand in front of the cart and press\nthe Action button ([C,4]Circle[C,5]) to grab it.')
        self.assertEqual(' '.join(result.split()), text)
        self.assertTrue(all(color_visible_length(line) <= 39 for line in result.split('\n')))

    def test_dynamic_commands_keep_their_width_and_long_words_are_rejected(self):
        self.assertEqual(color_visible_length('[C,5]A[NP,1]'), len('A[NP,1]'))
        for text in ('a' * 40, 'one two three four five six'):
            with self.assertRaisesRegex(ValueError, 'window_profile'):
                wrap_colored(text, 10, 1)

    def test_trailing_reset_and_nested_color_runs_survive(self):
        text = '[C,5]Hold the Action button and use the left analog stick to move the cart.[C,15]'
        result = wrap_colored(text, 39, 2)
        self.assertEqual(' '.join(result.split()), text)
        self.assertTrue(result.endswith('[C,15]'))


if __name__ == '__main__':
    unittest.main()
