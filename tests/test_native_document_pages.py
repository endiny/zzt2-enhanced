"""Source-backed inventory reader example, including actual page-controller code."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from audit_native_pages import source, page_count, copy_page, navigate, DOCUMENTS, DELTA
from news_mips import Machine


class NativeDocumentPagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = source()
        cls.overlay = (ROOT / 'extracted/jp/archives/ROOT/OVERLAY/DISC/IMENU_READ.BIN').read_bytes()

    def test_original_document_pages_without_visible_markers(self):
        for (offset, record, _), expected_count in zip(DOCUMENTS, (6, 6, 7)):
            count = page_count(self.data, record + DELTA)
            self.assertEqual(count, expected_count)
            pages = [copy_page(self.data, record + DELTA, i) for i in range(count)]
            self.assertTrue(all(b'<p>' not in page for page in pages))
            original = self.data[offset:self.data.index(0, offset)]
            self.assertEqual(b' '.join(pages).split(), original.replace(b'<p>', b'').split())

    def test_existing_parser_can_make_two_short_hint_pages(self):
        data = bytearray(self.data)
        text = b'First hint.\nLine two.<p>\nSecond hint.\nLine two.'
        offset, record, _ = DOCUMENTS[0]
        data[offset:offset + len(text) + 1] = text + b'\0'
        self.assertEqual(page_count(data, record + DELTA), 2)
        self.assertEqual(copy_page(data, record + DELTA, 0), b'First hint.\nLine two.')
        self.assertEqual(copy_page(data, record + DELTA, 1), b'Second hint.\nLine two.')

    def test_forward_backward_boundaries_and_confirm(self):
        cases = ((0, 'none', 0, 0), (0, 'next', 1, 1), (1, 'previous', 0, 1),
                 (0, 'previous', 0, 2), (5, 'next', 5, 2),
                 (0, 'confirm', 1, 1), (5, 'confirm', 5, -1))
        for page, action, expected_page, expected_result in cases:
            self.assertEqual(navigate(self.data, self.overlay, page, 6, action),
                             (expected_page, expected_result))

    def test_document_selection_resets_page_to_zero(self):
        m = Machine(self.data)
        base = int.from_bytes(self.overlay[8:12], 'little')
        m.mem.update({base + i: c for i, c in enumerate(self.overlay)})
        m.r[17] = 0x850000
        m.write(0x8500a0, 5)
        m.run(base + 0x1924 - DELTA, base + 0x1928 - DELTA)
        self.assertEqual(m.read(0x8500a0, 4), 0)


if __name__ == '__main__':
    unittest.main()
