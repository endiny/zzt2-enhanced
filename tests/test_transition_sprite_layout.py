"""Screen-space coverage and exact mutation boundaries for transition labels."""
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from transition_sprite_layout import specification,apply
from news_mips import Machine, DELTA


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
                else:self.assertLessEqual(x+256,616)
                if row['unit'].endswith('ANGELINA_LOCATION'):angelina.append(x)
        self.assertEqual(count,38+2*18);self.assertEqual(angelina,[360]*4)

    def test_inventory_includes_every_location_movement_call(self):
        spec=specification();found=set()
        for file in {r['file'] for r in spec['sprites']}:
            data=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/file).read_bytes()
            for at in range(24,len(data)-4,4):
                if struct.unpack_from('<I',data,at)[0]!=0x0c0728bc:continue
                words=struct.unpack_from('<8I',data,at-24)
                if any(words[i]>>16!=0x2404+i for i in range(6)) or words[7]:continue
                args=[struct.unpack('<h',struct.pack('<H',w&65535))[0] for w in words[:6]]
                for row in spec['sprites']:
                    if row['file']==file and row['kind']=='location' and row['slot']==args[0] and row['y']==args[2]==args[4]:
                        found.add((file,at-24))
        self.assertEqual(found,{(r['file'],r['instruction_offset']) for r in spec['animations']})
        self.assertEqual(len(found),18)

    def test_native_movement_uses_safe_destination_and_preserves_distance_and_time(self):
        stock=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        for animation in specification()['animations']:
            file=animation['file'];original=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/file).read_bytes()
            data,_=apply(original,file);at=animation['instruction_offset']
            words=struct.unpack_from('<8I',data,at)
            args=[struct.unpack('<h',struct.pack('<H',w&65535))[0] for w in words[:6]]
            self.assertEqual(args[1]-args[3],animation['start_x']-animation['end_x'])
            self.assertEqual(args[2:6:2],[animation['y']]*2)
            self.assertEqual(args[5],animation['frames'])
            row=next(r for r in specification()['sprites'] if r['file']==file and r['record_offset']==animation['record_offset'])
            self.assertEqual(args[3],struct.unpack_from('<h',data,row['record_offset']+6)[0])
            self.assertLessEqual(args[3]+row['width'],616)
            m=Machine(stock);ctx=0x900100;descriptor=0x900200
            m.write(ctx,descriptor);m.write(descriptor+4,0,1)
            m.r[4]=ctx;m.r[5:10]=args[1:]
            m.run(0x223470-DELTA)
            self.assertEqual([m.read(ctx+off,4,True) for off in (0x18,0x1c,0x28,0x2c,0x30)],args[1:])

    def test_changed_movement_code_fails_closed(self):
        animation=specification()['animations'][0]
        data=bytearray((ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/animation['file']).read_bytes())
        data[animation['instruction_offset']+24]^=1
        with self.assertRaises(ValueError):apply(data,animation['file'])

    def test_changed_native_record_fails_closed(self):
        row=specification()['sprites'][0]
        data=bytearray((ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/row['file']).read_bytes())
        data[row['record_offset']+20]^=1
        with self.assertRaises(ValueError):apply(data,row['file'])


if __name__=='__main__':unittest.main()
