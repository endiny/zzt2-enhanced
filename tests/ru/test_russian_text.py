"""Guards for Russian source text, independent of font/rendering support."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/ru'))
from prepare_russian_chapter1 import validate_text


class RussianTextTests(unittest.TestCase):
    def test_preserves_cyrillic_and_long_full_text(self):
        text = '[C,7]Ёжик и щука[C,15]. ' + 'Длинный перевод без сокращений. ' * 30
        self.assertEqual(validate_text('[C,7]日本語[C,15]', text).decode('cp932'), text)

    def test_rejects_wrong_name_command(self):
        with self.assertRaisesRegex(ValueError, 'Command mismatch'):
            validate_text('[PIL,1]君', '[PIF,1]!')

    def test_rejects_lost_memory_card_size(self):
        with self.assertRaisesRegex(ValueError, 'Command mismatch'):
            validate_text('<mn>ＫＢ', 'Свободно КБ')

    def test_rejects_reordered_color_commands(self):
        with self.assertRaisesRegex(ValueError, 'Command mismatch'):
            validate_text('[C,7]駅[C,15]', '[C,15]Станция[C,7]')

    def test_rejects_unsupported_typography(self):
        with self.assertRaises(UnicodeEncodeError):
            validate_text('日本語', 'Слово\u2014слово')

    def test_rejects_empty_or_nul(self):
        for text in ('', '  ', 'Текст\0'):
            with self.assertRaises(ValueError):
                validate_text('日本語', text)


if __name__ == '__main__':
    unittest.main()
