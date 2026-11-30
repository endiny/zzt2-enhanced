"""Temporary English menu art must not alter the RU text/font pipeline."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts/ru'), str(ROOT / 'scripts'), str(Path(__file__).parent)]
from build_chapter1 import prepare, fixed_resource_patches
from prepare_inventory_menu_buttons import prepare_archives


class RussianInventoryButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.with_buttons = prepare()
        with patch('build_chapter1.prepare_menu_archives', return_value=({}, {'archives': []})):
            cls.without_buttons = prepare()

    def test_only_six_menu_resources_change_and_ru_text_font_elf_are_preserved(self):
        before, after = self.without_buttons, self.with_buttons
        expected, _ = prepare_archives(spec_path='translation/ru/ui/inventory_buttons.json')
        self.assertEqual(set(after[3]) - set(before[3]), set(expected))
        self.assertEqual(len(expected), 6)
        for name, data in before[3].items():
            self.assertEqual(after[3][name], data, name)
        for name, data in expected.items():
            self.assertEqual(after[3][name], data)
        for i in (4, 5, 6, 7):
            self.assertEqual(before[i], after[i])
        self.assertEqual(before[-1]['entries'], after[-1]['entries'])
        self.assertEqual(before[-1]['held_entries'], after[-1]['held_entries'])

    def test_menu_dat_are_scheduled_at_original_extents_but_relocated_fonts_are_not(self):
        _, disc, members, resources, _, _, _, _, spec = self.with_buttons
        patches = dict(fixed_resource_patches(disc, members, resources, spec['fat_changes']))
        for i in range(1, 7):
            name = f'IMENU/IMENU_PL{i:02}.DAT'
            address = disc['ROOT.DAT']['offset'] + members[name]['offset']
            self.assertEqual(patches[address], resources[name])
        for row in spec['fat_changes']:
            old_address = disc['ROOT.DAT']['offset'] + members[row['file']]['offset']
            self.assertNotIn(old_address, patches)


if __name__ == '__main__':
    unittest.main()
