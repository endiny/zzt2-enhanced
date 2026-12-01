"""Screen-space coverage and exact mutation boundaries for transition labels."""
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from transition_sprite_layout import specification,apply


class TransitionSpriteTests(unittest.TestCase):
    def test_inventory_covers_all_native_records_and_reused_labels(self):
        spec=specification()
        ids={int(Path(x['member']).stem) for x in catalog.read(ROOT/'translation/graphics/transition-titles-inventory.json')['copies']}
        found=set()
        for p in (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC').glob('*.BIN'):
            data=p.read_bytes()
            for at in range(0,len(data)-31,16):
                slot,texture,flags,x,y,w,h,pad=struct.unpack_from('<8h',data,at)
                if texture in ids and flags==0 and (w,h)==(256,32) and data[at+16:at+28]==struct.pack('<3f',0,1,1):
                    found.add((p.name,at))
        self.assertEqual(found,{(r['file'],r['record_offset']) for r in spec['sprites']})
        self.assertEqual(len(found),80)
        self.assertEqual(sum(r['screen_right']>640 for r in spec['sprites']),26)

    def test_all_bounds_safe_and_only_x_changes(self):
        spec=specification();count=0;angelina=[]
        for file in {r['file'] for r in spec['sprites']}:
            original=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/file).read_bytes()
            new,patches=apply(original,file);count+=len(patches)
            allowed={i for p in patches for i in range(p['offset'],p['offset']+2)}
            self.assertEqual(len(new),len(original))
            self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(original,new))))
            for row in (r for r in spec['sprites'] if r['file']==file):
                at=row['record_offset'];x=struct.unpack_from('<h',new,at+6)[0]
                self.assertGreaterEqual(x,0);self.assertLessEqual(x+256,640)
                if row['kind']=='date':self.assertEqual(x,row['x'])
                else:self.assertLessEqual(x+256,632)
                if row['unit'].endswith('ANGELINA_LOCATION'):angelina.append(x)
        self.assertEqual(count,28);self.assertEqual(angelina,[376]*4)

    def test_changed_native_record_fails_closed(self):
        row=specification()['sprites'][0]
        data=bytearray((ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/row['file']).read_bytes())
        data[row['record_offset']+20]^=1
        with self.assertRaises(ValueError):apply(data,row['file'])


if __name__=='__main__':unittest.main()
