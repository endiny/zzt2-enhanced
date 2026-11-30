"""Guard the actual builder integration of US button payloads into JP archives."""
import copy
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_chapter1 import prepare, read
from prepare_inventory_menu_buttons import original, prepare_archives, texture, rgba32_to_rgba16


class InventoryButtonAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = read('translation/dialogue/chapter1_bank.json')
        cls.spec['inventory_buttons_patch'] = 'us_payloads_v1'
        cls.enabled = prepare(cls.spec)
        baseline = copy.deepcopy(cls.spec)
        baseline.pop('inventory_buttons_patch')
        cls.disabled = prepare(baseline)

    def test_texture_flag_preserves_all_text_and_engine_patches(self):
        # The only additions are selected asset spans. No overlay, ELF,
        # bank or existing pointer/engine patch changes are permitted.
        for index in (0, 1, 2, 3):
            self.assertEqual(self.enabled[index], self.disabled[index])
        new = self.enabled[4]
        old = self.disabled[4]
        self.assertEqual(new[:len(old)], old)
        self.assertEqual(len(new) - len(old), 132)
        self.assertEqual(self.enabled[-1]['engine_patches'], self.disabled[-1]['engine_patches'])

    def test_iso_spans_produce_donor_pixels_but_keep_jp_headers_and_other_members(self):
        manifest = self.enabled[0]
        root_offset = next(r['offset'] for r in manifest['disc'] if r['path'] == 'ROOT.DAT')
        members = {r['path']: r for r in manifest['archives']['ROOT']}
        candidates, _ = prepare_archives()
        extra = self.enabled[4][len(self.disabled[4]):]
        profiles = read('translation/ui/inventory_buttons.json')['textures']
        for file, expected in candidates.items():
            _, jp, left = original('jp', Path(file).name)
            _, us, right = original('undub', Path(file).name)
            base = root_offset + members[file]['offset']
            patches = [(at - base, old, new) for at, old, new in extra
                       if base <= at < base + len(jp)]
            self.assertEqual(len(patches), 22)
            rebuilt = bytearray(jp)
            for offset, old, new in patches:
                self.assertEqual(jp[offset:offset + len(old)], old)
                rebuilt[offset:offset + len(new)] = new
            self.assertEqual(bytes(rebuilt), expected)
            selected = {p['member']: p for p in profiles}
            for member, row in left.items():
                start, end = row['offset'], row['offset'] + row['size']
                if member not in selected:
                    self.assertEqual(rebuilt[start:end], jp[start:end])
                    continue
                info = texture(jp[start:end], selected[member])
                donor = us[right[member]['offset']:right[member]['offset'] + right[member]['size']]
                self.assertEqual(rebuilt[start:start + info['start']], jp[start:start + info['start']])
                image_end = info['start'] + info['image_bytes']
                self.assertEqual(rebuilt[start + info['start']:start + image_end], donor[info['start']:image_end])
                if selected[member].get('donor_palette_conversion'):
                    for i in range(info['colors']):
                        packed = struct.unpack_from('<H', rebuilt, start + image_end + i * 2)[0]
                        r, g, b, a = donor[image_end + i * 4:image_end + i * 4 + 4]
                        for shift, channel in zip((0, 5, 10), (r, g, b)):
                            expanded = ((packed >> shift) & 31) * 255 / 31
                            self.assertLessEqual(abs(expanded - channel), 255 / 62 + 0.001)
                        self.assertEqual(bool(packed & 0x8000), a >= 64)
                else:
                    self.assertEqual(rebuilt[start + image_end:start + info['end']], donor[image_end:info['end']])
                self.assertEqual(rebuilt[start + info['end']:end], jp[start + info['end']:end])

    def test_unknown_texture_strategy_is_rejected(self):
        spec = copy.deepcopy(self.spec)
        spec['inventory_buttons_patch'] = 'copy_whole_us_archives'
        with self.assertRaisesRegex(ValueError, 'Unknown inventory button'):
            prepare(spec)

    def test_standalone_give_and_other_tab_states_are_not_omitted(self):
        selected = {r['member'] for r in read('translation/ui/inventory_buttons.json')['textures']}
        for number in (22, 23, 24, 25, 32, 33, 34, 37, 39, 40, 41, 42, 43, 44):
            self.assertIn(f'TEX/296{number:02}.TM2', selected)

    def test_rgba16_conversion_retains_channel_order_and_alpha_threshold(self):
        rgba = bytes([0, 0, 0, 0, 255, 255, 255, 128, 255, 0, 0, 63,
                      255, 0, 0, 64, 0, 255, 0, 128, 0, 0, 255, 128])
        self.assertEqual(struct.unpack('<6H', rgba32_to_rgba16(rgba)),
                         (0x0000, 0xffff, 0x001f, 0x801f, 0x83e0, 0xfc00))


if __name__ == '__main__':
    unittest.main()
