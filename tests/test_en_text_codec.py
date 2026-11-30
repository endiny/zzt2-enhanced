import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from en_text_codec import encode_text
from global_text_bank import build_bank, BANK_VA
from playtest_layout import glyph_steps, line_width


class NativeGlyphCodecTests(unittest.TestCase):
    def test_existing_ascii_bytes_stay_identical(self):
        text = ''.join(chr(c) for c in range(32, 127)) + '\n'
        self.assertEqual(encode_text(text), text.encode('ascii'))

    def test_original_button_pair_and_fullwidth_latin(self):
        self.assertEqual(encode_text('A○B'), b'A\x81\x9bB')
        self.assertEqual(encode_text('ＰＡＵＳＥ'), 'ＰＡＵＳＥ'.encode('cp932'))
        for char in ('×', '△', '□', '←', '→'):
            self.assertEqual(len(encode_text(char)), 2)

    def test_unapproved_or_missing_font_glyph_is_rejected(self):
        for char in ('漢', '◎', '☃', 'ａ'):
            with self.subTest(char=char), self.assertRaises(UnicodeEncodeError):
                encode_text(char)
        for text in ('bad\0text', 'bad\ttext', 'bad\x7ftext'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                encode_text(text)

    def test_bank_deduplicates_mixed_encoded_targets(self):
        text = '[C,4]○[C,15]'
        bank, addresses = build_bank([dict(target_en=text), dict(target_en=text)])
        self.assertEqual(bank, text.encode('cp932') + b'\0')
        self.assertEqual(addresses, {text.encode('cp932'): BANK_VA})

    def test_layout_uses_full_step_for_two_byte_glyph(self):
        with patch('playtest_layout.advances', side_effect=lambda text: [12]*len(text)):
            self.assertEqual(glyph_steps('A○B'), [12, 24, 12])
            self.assertEqual(line_width('A○B'), 60)
            self.assertEqual(line_width('ＰＡＵＳＥ'), 120)


if __name__ == '__main__':
    unittest.main()
