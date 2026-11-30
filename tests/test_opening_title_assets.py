"""Verify title-only ISO changes retain all existing text and engine patches."""
import copy
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_chapter1 import prepare,read
from prepare_opening_title_probe import prepare_opening_titles
from extract import archive_entries

class OpeningTitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=read('build/build_spec.json');cls.spec['opening_titles_patch']='fontall_v1'
        cls.on=prepare(cls.spec);off=copy.deepcopy(cls.spec);off.pop('opening_titles_patch');cls.off=prepare(off)

    def test_bank_elf_overlays_and_existing_patches_are_unchanged(self):
        for n in (0,1,2,3):self.assertEqual(self.on[n],self.off[n])
        self.assertEqual(self.on[-1]['engine_patches'],self.off[-1]['engine_patches'])
        old={p[0]:p for p in self.off[4]};new={p[0]:p for p in self.on[4]}
        self.assertTrue(all(new[k]==v for k,v in old.items()));self.assertEqual(len(new)-len(old),3)

    def test_three_spans_reproduce_candidate_and_preserve_headers_fat_and_other_members(self):
        candidate,report=prepare_opening_titles();manifest=self.on[0]
        member=next(r for r in manifest['archives']['ROOT'] if r['path']==report['source'])
        base=next(r['offset'] for r in manifest['disc'] if r['path']=='ROOT.DAT')+member['offset']
        path=ROOT/'extracted/jp/archives/ROOT'/report['source'];original=path.read_bytes();rebuilt=bytearray(original)
        # Other active graphic patches may share this archive. Reconstruct only
        # the three spans introduced by enabling the opening-title package.
        previous={p[0]:p for p in self.off[4]}
        extra=[p for p in self.on[4] if base<=p[0]<base+len(original) and previous.get(p[0])!=p]
        self.assertEqual(len(extra),3)
        for at,old,new in extra:
            p=at-base;self.assertEqual(rebuilt[p:p+len(old)],old);rebuilt[p:p+len(new)]=new
        self.assertEqual(bytes(rebuilt),candidate)
        changed={r['member'] for r in report['members']}
        for e in archive_entries(path,path):
            start=e['offset'];end=start+e['size'];self.assertEqual(rebuilt[start:start+64],original[start:start+64])
            if e['path'] not in changed:self.assertEqual(rebuilt[start:end],original[start:end])

    def test_unknown_strategy_is_rejected(self):
        s=copy.deepcopy(self.spec);s['opening_titles_patch']='whole_us_archive'
        with self.assertRaisesRegex(ValueError,'Unknown opening title'):prepare(s)

if __name__=='__main__':unittest.main()
