"""Execute native paging for the two duplicated police lines reported in S09."""
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from news_mips import DELTA
from test_wall_report_subtitles import WallReportTests

KEYS=[f'segments/S09/scene::MES_02_03_00_{n:03d}_EVE' for n in [11,183,14,184]]


class SaekiPoliceDialoguePagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec,_=catalog.compile_current()
        cls.targets={e['id']:e['target_en'] for e in cls.spec['entries']}
        cls.index,cls.profiles,cls.rows=catalog.load()
        WallReportTests.setUpClass();cls.helper=WallReportTests()

    def pages(self,text):
        machine,ctx,lines=self.helper.controller(text)
        pages=[lines]
        while machine.read(ctx,1)==3:
            machine.hooks[0x880110]=lambda m:m.r.__setitem__(2,1)
            machine.r[4]=ctx;machine.run(0x194380-DELTA,limit=300000)
            machine.hooks[0x880110]=lambda m:m.r.__setitem__(2,0)
            for frame in range(400):
                machine.r[4]=ctx;machine.run(0x194380-DELTA,limit=300000)
                if machine.read(ctx,1)!=2:break
            pages.append([bytes(machine.read(0x850000+r*44+i,1) for i in range(44)).rstrip(b' \0') for r in range(2)])
            self.assertLessEqual(len(pages),4)
        self.assertEqual(machine.read(ctx,1),1)
        return pages

    def test_old_layout_reproduces_two_and_three_pages(self):
        self.assertEqual(len(self.pages('Have you found\nSaeki\nYuko?')),2)
        self.assertEqual(len(self.pages('Quit taking this so lightly!\nSaeki\nYuko is a\ndangerous criminal who killed her\nbrother!')),3)

    def test_both_copies_use_one_and_two_pages_with_default_and_reserved_names(self):
        for key in KEYS:
            target=self.targets[key.rsplit('::',1)[1]]
            expected=1 if '_011_' in key or '_183_' in key else 2
            for surname,given in [('Saeki','Yuko'),('X'*20,'Y'*20)]:
                expanded=target.replace('[PIL,2]',surname).replace('[PIF,2]',given)
                pages=self.pages(expanded)
                self.assertEqual(len(pages),expected,(key,surname))
                shown=' '.join(line.decode() for page in pages for line in page if line)
                self.assertEqual(catalog.normalized(shown),catalog.normalized(expanded))

    def test_translation_and_commands_unchanged_and_profiles_enforced(self):
        for key in KEYS:
            target=self.targets[key.rsplit('::',1)[1]]
            self.assertEqual(catalog.normalized(target),catalog.normalized(self.rows[key].msgstr))
            profile=self.profiles[self.index['units'][key]['profile']]
            self.assertEqual(profile['columns'],42)
            self.assertEqual(catalog.sha(target.encode()),profile['approved_targets_sha256'][key])
            self.assertTrue(all(len(line.replace('[PIL,2]','X'*20).replace('[PIF,2]','Y'*20))<=42 for line in target.splitlines()))


if __name__=='__main__':unittest.main()
