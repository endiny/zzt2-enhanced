"""Lossless compact targets and the Saeki MPEG arena allocation regression."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from global_text_bank import BANK_VA, build_bank
from en_text_codec import encode_text
from news_mips import Machine, DELTA


class CompactBankTests(unittest.TestCase):
    def test_suffixes_keep_nul_and_lf_and_order_does_not_change_addresses(self):
        texts = ['An emergency\nbroadcast.', 'broadcast.', 'cast.', '', '○', 'Ａ', '`']
        entries = [dict(target_en=text) for text in texts]
        bank, addresses = build_bank(entries)
        self.assertEqual((bank, addresses), build_bank(list(reversed(entries))))
        for text in texts:
            raw = encode_text(text)
            at = addresses[raw] - BANK_VA
            self.assertEqual(bank[at:at + len(raw) + 1], raw + b'\0')
        self.assertEqual(addresses[b'broadcast.'], addresses[b'cast.'] - 5)
        # CP932 fullwidth A ends in 0x60: ASCII ` must have its own boundary.
        self.assertNotEqual(addresses[b'`'], addresses[encode_text('Ａ')] + 1)

    def test_saeki_second_frame_and_dma_packet_fit_after_current_bank_compaction(self):
        # Captured state SHA9bd699c6..., arena6A39B0 after first frame+packet.
        # Use the current PO recipe rather than a hand-maintained text copy.
        import en_catalog as catalog
        from build_chapter1 import prepare
        spec, _ = catalog.compile_current()
        _, _, _, _, _, report = prepare(spec)
        old_heap = 0x8bf480
        new_heap = report['bank']['heap_start']
        # Conservatively count only whole 2KiB shifts, covering resource
        # alignment between arena origin and the captured video allocations.
        savings = (old_heap - new_heap) // 2048 * 2048
        # Keep at least 28KiB after the previously failing frame+packet, not
        # merely the ~1KiB left by string compaction alone.
        self.assertGreaterEqual(savings, 45056)
        elf = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
        arena, cursor, end = 0x6a39b0, 0x1fd1800, 0x1fd6070
        for shift, should_fit in ((0, False), (savings, True)):
            m = Machine(elf)
            m.write(arena + 4, end)
            m.write(arena + 12, cursor - shift)
            m.write(arena + 0x11c, 18)
            m.r[4:7] = [arena, 64, 32768]
            logs = []
            m.hooks[0x2c5840] = lambda c: logs.append(c.r[5])
            m.run(0x2d0f10 - DELTA)
            if not should_fit:
                self.assertEqual(m.r[2], 0)
                self.assertEqual(logs, [14224])
                self.assertEqual(m.read(arena + 12, 4), cursor)
                continue
            self.assertNotEqual(m.r[2], 0)
            # 128px -> 8 macroblocks/row: align64((8*6+5)*16)=896.
            m.r[4:7] = [arena, 64, 896]
            m.run(0x2d0f10 - DELTA)
            self.assertNotEqual(m.r[2], 0)
            self.assertFalse(logs)
            self.assertGreaterEqual(end - m.read(arena + 12, 4), 28 * 1024)


if __name__ == '__main__':
    unittest.main()
