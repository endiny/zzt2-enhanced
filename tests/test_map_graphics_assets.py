"""Integration checks for map pixels plus paired sprite-coordinate patches."""
import copy
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_chapter1 import prepare,read
from prepare_map_graphics_probe import prepare_map_archives,original
from news_mips import Machine,DELTA

class MapGraphicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=copy.deepcopy(read('translation/dialogue/chapter1_bank.json'))
        cls.spec['map_graphics_patch']='native_map_v1'
        current_ids={r['id'] for r in cls.spec['executable_entries']}
        cls.spec['executable_entries'].extend(r for r in read('translation/ui/map_strings.json')['entries'] if r['id'] not in current_ids)
        cls.enabled=prepare(cls.spec)
        baseline=copy.deepcopy(cls.spec);baseline.pop('map_graphics_patch')
        cls.disabled=prepare(baseline)

    def test_only_ten_sprite_words_change_in_elf_and_text_stays_identical(self):
        on,off=self.enabled,self.disabled
        self.assertEqual(on[1],off[1]);self.assertEqual(on[3],off[3])
        assets=on[-1]['map_graphic_assets'];allowed=set()
        all_patches=assets['sprite_coordinate_patches']+assets['date_renderer_patches']
        for row in all_patches:
            start=int(row['file_offset'],0);size=len(bytes.fromhex(row['expected_hex']));allowed.update(range(start,start+size))
            self.assertEqual(on[2][start:start+size],bytes.fromhex(row['replacement_hex']))
            self.assertEqual(off[2][start:start+size],bytes.fromhex(row['expected_hex']))
            if 'new_x' in row:self.assertLessEqual(row['new_x']+32,640)
        self.assertEqual(len(assets['sprite_coordinate_patches']),10)
        self.assertEqual(len(on[2]),len(off[2]))
        self.assertTrue(all(i in allowed for i,(a,b) in enumerate(zip(on[2],off[2])) if a!=b))
        self.assertEqual(on[-1]['engine_patches'][:-len(all_patches)],off[-1]['engine_patches'])

    def test_iso_texture_spans_rebuild_exact_candidates_and_leave_all_other_patches(self):
        manifest=self.enabled[0];root=next(r['offset'] for r in manifest['disc'] if r['path']=='ROOT.DAT')
        members={r['path']:r for r in manifest['archives']['ROOT']};candidates,_=prepare_map_archives()
        old={p[0]:p for p in self.disabled[4]};new={p[0]:p for p in self.enabled[4]}
        self.assertTrue(all(new[k]==v for k,v in old.items()))
        self.assertEqual(len(new)-len(old),14)
        for file,expected in candidates.items():
            _,original_data,entries=original('jp',file);rebuilt=bytearray(original_data)
            base=root+members[file]['offset']
            patches=[p for k,p in new.items() if k not in old and base<=k<base+len(rebuilt)]
            self.assertEqual(len(patches),7)
            for at,before,after in patches:
                pos=at-base;self.assertEqual(rebuilt[pos:pos+len(before)],before);rebuilt[pos:pos+len(after)]=after
            self.assertEqual(bytes(rebuilt),expected)
            for name,e in entries.items():
                start=e['offset'];self.assertEqual(rebuilt[start:start+64],original_data[start:start+64])
                if name=='TEX/12523.TM2':
                    for y in range(464):
                        if y>=450:
                            pos=start+64+y*72
                            self.assertEqual(rebuilt[pos:pos+72],original_data[pos:pos+72])

    def test_unknown_strategy_rejected(self):
        spec=copy.deepcopy(self.spec);spec['map_graphics_patch']='whole_us_dat'
        with self.assertRaisesRegex(ValueError,'Unknown map graphics'):prepare(spec)

    def test_new_headers_keep_native_palette_and_pixels_outside_label_regions(self):
        candidates,_=prepare_map_archives()
        from map_header_graphics import prepare_header
        font=(ROOT/'extracted/jp/archives/ROOT/FONT/FONTALL.DAT').read_bytes()
        table=(ROOT/'extracted/jp/archives/ROOT/FONT/FONTALL.TBL').read_bytes()
        for archive,changed in candidates.items():
            _,source,entries=original('jp',archive)
            for n in (12521,12554):
                e=entries[f'TEX/{n}.TM2'];start=e['offset'];size=e['size']
                old=source[start:start+size];new=changed[start:start+size]
                image_bytes=struct.unpack_from('<I',old,24)[0]
                self.assertEqual(new[:64],old[:64])
                self.assertEqual(new[64+image_bytes:],old[64+image_bytes:])
                if n==12521:
                    # Bottom tear, edges and original background below label remain exact.
                    self.assertEqual(new[64+48*200:],old[64+48*200:])
                else:
                    self.assertEqual(new[64+320*18//2:],old[64+320*18//2:])
                with self.assertRaisesRegex(ValueError,'exceeds native texture'):
                    prepare_header(old,n,'Very long label '*50,font,table,dict(x=10,y=2,size=22))

    def test_date_code_prints_each_complete_date_once_without_substring_copy(self):
        elf=self.enabled[2];report=self.enabled[-1]['bank'];bank_start=report['bank_file_offset'];bank_va=report['bank_va']
        for i in range(4):
            m=Machine(elf);m.mem.update({bank_va+k:v for k,v in enumerate(elf[bank_start:])})
            m.r[16]=0x433c00+i*32;printed=[];positions=[]
            m.hooks[0x32f620]=lambda vm:positions.append((vm.r[4],vm.r[5]))
            m.hooks[0x32f100]=lambda vm:printed.append(vm.string(vm.r[4]).decode('ascii'))
            m.run(0x28e114-DELTA,0x28e210-DELTA)
            self.assertEqual(printed,[f'December {24+i}'])
            self.assertEqual(positions,[(58,82)])

if __name__=='__main__':unittest.main()
