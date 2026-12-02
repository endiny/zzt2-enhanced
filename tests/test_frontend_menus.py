import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import en_catalog as catalog
from prepare_epilogue_menus import prepare, unpack
from extract import archive_entries

SPEC = 'translation/graphics/frontend-menus.json'


class FrontendMenusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.report = prepare(spec_path=SPEC)

    def test_only_declared_label_rectangles_change(self):
        spec = catalog.read(ROOT/SPEC)
        for archive, selections in spec['archives'].items():
            path = ROOT/'extracted/jp/archives/ROOT'/archive
            old = path.read_bytes(); new = self.files[archive]
            self.assertEqual(len(old), len(new))
            entries = {e['path']: e for e in archive_entries(path,path)}
            allowed_bytes = set()
            for selected in selections:
                entry = entries[selected['member']]; start = entry['offset']; end = start+entry['size']
                info, before, _ = unpack(old[start:end]); _, after, _ = unpack(new[start:end])
                self.assertEqual(old[start:start+64], new[start:start+64])
                palette = start+info['palette_offset']
                self.assertEqual(old[palette:end], new[palette:end])
                boxes = [line['box'] for line in selected['lines']]+[r['box'] for r in selected.get('clear_rects',[])]
                boxes += [[dx,dy,dx+iw,dy+ih] for sx,sy,dx,dy,iw,ih in selected.get('native_icons',[])]
                for y in range(info['height']):
                    for x in range(info['width']):
                        if not any(x0<=x<x1 and y0<=y<y1 for x0,y0,x1,y1 in boxes):
                            self.assertEqual(before[y][x],after[y][x],(archive,selected['member'],x,y))
                allowed_bytes.update(range(start+64,start+64+info['image_bytes']))
            self.assertTrue(all(a==b or i in allowed_bytes for i,(a,b) in enumerate(zip(old,new))))

    def test_all_separate_option_copies_match(self):
        def member(archive,name):
            path=ROOT/'extracted/jp/archives/ROOT'/archive
            e=next(e for e in archive_entries(path,path) if e['path']==name)
            return self.files[archive][e['offset']:e['offset']+e['size']]
        for archive, name in [('OPTION0','29801'),('OPTION2','29800'),('OPTION3','29804')]:
            self.assertEqual(member('OPTION/OPTION.DAT','TEX/'+name+'.TM2'),
                             member('OPTION/'+archive+'.DAT','TEX/'+name+'.TM2'))
        self.assertEqual(member('OPTION/OPTION.DAT','TEX/29084.TM2'),
                         member('OPTION/OPTION1.DAT','TEX/29084.TM2'))

    def test_endings_preserves_frame_and_native_glyph_pixels(self):
        _,_,rows=catalog.load()
        self.assertEqual(rows['graphics/epilogue_menus::FROZEN_MEMORIES'].msgstr,'Frozen Memories')
        archive='TITLE/TITLE.DAT';path=ROOT/'extracted/jp/archives/ROOT'/archive
        e=next(e for e in archive_entries(path,path) if e['path']=='TEX/12665.TM2')
        _,before,_=unpack(path.read_bytes()[e['offset']:e['offset']+e['size']])
        _,after,_=unpack(self.files[archive][e['offset']:e['offset']+e['size']])
        line=catalog.read(ROOT/SPEC)['archives'][archive][0]['lines'][0]
        for y in [199,200,215,216]:self.assertEqual(before[y],after[y])
        placement=next(p for p in self.report['placements'] if p['unit'].endswith('FROZEN_MEMORIES'))
        self.assertEqual(placement['text'],'ENDINGS')
        x,y=placement['x'],placement['y']
        for ch in 'ENDINGS':
            sx,sy,ex,ey=line['native_glyphs'][ch]
            for iy in range(ey-sy):self.assertEqual(after[y+iy][x:x+ex-sx],before[sy+iy][sx:ex])
            x+=ex-sx+line['glyph_gap']

    def test_brightness_line_gaps_have_no_japanese_residue(self):
        archive='OPTION/OPTION.DAT';path=ROOT/'extracted/jp/archives/ROOT'/archive
        e=next(e for e in archive_entries(path,path) if e['path']=='TEX/29800.TM2')
        _,after,_=unpack(self.files[archive][e['offset']:e['offset']+e['size']])
        for y in [344,365,*range(386,394)]:
            self.assertEqual(after[y][100:550],[0]*450,y)

    def test_donor_text_cannot_silently_ignore_changed_po(self):
        index,profiles,rows=catalog.load();rows=copy.deepcopy(rows)
        rows['graphics/frontend_menus::POSITION_TITLE'].msgstr='Changed wording'
        with patch.object(catalog,'load',return_value=(index,profiles,rows)):
            with self.assertRaisesRegex(ValueError,'Donor label differs from PO'):
                prepare(spec_path=SPEC)

    def test_main_labels_have_transparent_background(self):
        archive='OPTION/OPTION.DAT';path=ROOT/'extracted/jp/archives/ROOT'/archive
        e=next(e for e in archive_entries(path,path) if e['path']=='TEX/29801.TM2')
        _,grid,colors=unpack(self.files[archive][e['offset']:e['offset']+e['size']])
        selected=next(m for m in catalog.read(ROOT/SPEC)['archives'][archive] if m['member']=='TEX/29801.TM2')
        for line in selected['lines']:
            x0,y0,x1,y1=line['box']
            self.assertTrue(all(colors[grid[y0][x]][3]==0 for x in range(x0,x1)),line['unit'])

    def test_repacked_help_preserves_control_pixels(self):
        archive='OPTION/OPTION.DAT';path=ROOT/'extracted/jp/archives/ROOT'/archive
        e=next(e for e in archive_entries(path,path) if e['path']=='TEX/29801.TM2')
        _,old,_=unpack(path.read_bytes()[e['offset']:e['offset']+e['size']])
        _,new,_=unpack(self.files[archive][e['offset']:e['offset']+e['size']])
        for y in range(207,264):self.assertEqual(new[y][198:503],old[y][167:472])

    def test_option_descriptors_keep_one_to_one_pixel_scale(self):
        import struct
        from frontend_sprite_layout import apply
        data=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/OPTION.BIN').read_bytes()
        patched,changes=apply(data)
        self.assertEqual(len(changes),10)
        for change in changes:
            texture,w,h,_,u,v,ex,ey=struct.unpack_from('<8H',patched,change['offset'])
            self.assertEqual((w,h),(ex-u,ey-v))
        altered=bytearray(data);altered[changes[0]['offset']+2]^=1
        with self.assertRaisesRegex(ValueError,'guard differs'):apply(altered)

    def test_generated_text_overflow_is_rejected(self):
        index,profiles,rows=catalog.load();rows=copy.deepcopy(rows)
        rows['graphics/frontend_menus::FROZEN_MEMORIES'].msgstr='ENDINGS'*30
        with patch.object(catalog,'load',return_value=(index,profiles,rows)):
            with self.assertRaisesRegex(ValueError,'exceeds native box'):
                prepare(spec_path=SPEC)


if __name__=='__main__':unittest.main()
