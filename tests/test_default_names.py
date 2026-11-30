"""Execute the defaults-only MIPS paths, including real PIL/PIF consumers."""
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_chapter1 import prepare,read
from default_names_patch import apply_elf,apply_title,helper_code,DELTA,COPY_CALLS
from news_mips import Machine


class DefaultNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=read('translation/dialogue/chapter1_bank.json')
        _,cls.bank,cls.elf,cls.overlays,cls.iso_patches,cls.report=prepare(cls.spec)
        cls.labels=cls.report['name_helpers']
        cls.original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.title=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/TITLE.BIN').read_bytes()

    def machine(self):
        m=Machine(self.elf)
        for i,c in enumerate(self.bank):m.write(0x865e80+i,c,1)
        for i,c in enumerate(self.overlays['TITLE.BIN']):m.write(0x743b80+i,c,1)

        def copy(m):
            dest,src,size=m.r[4:7]
            raw=[m.read(src+i,1) for i in range(size)]
            for i,c in enumerate(raw):m.write(dest+i,c,1)
            m.r[2]=dest
        def clear(m):
            for i in range(m.r[6]):m.write(m.r[4]+i,m.r[5],1)
            m.r[2]=m.r[4]
        def strcpy(m):
            m.put_string(m.r[4],m.string(m.r[5]));m.r[2]=m.r[4]
        m.hooks.update({0x2e29f0:copy,0x2e2ba8:clear,0x2e4e30:strcpy,
                        0x1eccf0:lambda m:None})  # friendship initializer outside this test
        return m

    def initialize(self,m):
        m.run(0x1ecb30-DELTA)

    def test_startup_keeps_legacy_slots_intact_and_points_at_complete_defaults(self):
        m=self.machine();self.initialize(m)
        prefix=self.labels['prefix']
        self.assertEqual(bytes(m.read(0x634350+i,1) for i in range(0xa2)),
                         bytes(m.read(prefix+i,1) for i in range(0xa2)))
        for ident in range(6):
            for field in range(3):
                ptr=m.read(0x637dd0+ident*20+4+field*4,4)
                self.assertEqual(ptr,m.read(0x405ea8+ident*20+field*4,4))
                self.assertEqual(m.read(0x634350+field*0x36+ident*9+8,1),0)
        self.assertEqual(m.string(m.read(0x637dd8,4)),b'Shinohara')
        self.assertEqual(m.string(m.read(0x637dd8+3*20,4)),b'Nishizaki')
        self.assertEqual(m.string(m.read(0x637dd4+4*20,4)),b'Man in White')

    def test_real_pil_and_pif_for_all_six_characters(self):
        m=self.machine();self.initialize(m)
        for ident in range(6):
            for parameter,field in ((1,1),(0,2)):
                context=0x800000
                m.write(context+0x30,ident+1)
                m.r[5:7]=[context,parameter]
                m.run(0x195060-DELTA)
                self.assertEqual(m.string(context+0xf8),
                                 m.string(m.read(0x405ea8+ident*20+field*4,4)))

    def test_save_restore_preserves_custom_names_and_every_other_state_byte(self):
        m=self.machine();self.initialize(m)
        saved=0x800000
        payload=bytes((i*17+3)%256 for i in range(0x36cb))
        for i,c in enumerate(payload):m.write(saved+i,c,1)
        m.put_string(saved+0x36,b'Custom')
        expected=bytes(m.read(saved+i,1) for i in range(0x36cb))
        m.r[4]=saved;m.run(0x1eca00-DELTA)
        self.assertEqual(bytes(m.read(0x634350+i,1) for i in range(0x36cb)),expected)
        self.assertEqual(m.string(0x634350+0x36),b'Custom')
        m.r[4]=0;m.run(0x1ec860-DELTA)
        self.assertEqual(m.string(m.r[2]),b'Shinohara')
        m.r[4]=0x820000;m.run(0x1eca10-DELTA)
        self.assertEqual(bytes(m.read(0x820000+i,1) for i in range(0x36cb)),
                         bytes(m.read(0x634350+i,1) for i in range(0x36cb)))

    def test_title_auto_confirm_skips_blank_commit_and_player_row_is_full(self):
        m=self.machine();self.initialize(m)
        before=dict(m.mem);sp=m.r[29]
        m.run(0x74d2b0-DELTA);self.assertEqual(m.r[2],1)
        m.run(0x74d580-DELTA)
        self.assertEqual(m.r[29],sp);self.assertEqual(m.mem,before)
        for ident in range(6):
            m.write(0x7558a0,ident)
            for selector in (0,1):
                m.r[4]=selector;m.run(0x74d6d0-DELTA)
                expected=m.read(0x405eac+ident*20+selector*4,4)
                self.assertEqual(m.r[2],expected)

    def test_predicates_fall_back_outside_six_and_preserve_native_prologue(self):
        m=self.machine()
        for entry in (0x1eb140,0x1eb240):
            for ident in range(6):
                m.r[4]=ident;sp=m.r[29];m.run(entry-DELTA)
                self.assertEqual(m.r[2],1);self.assertEqual(m.r[29],sp)
            for ident in (-1,6,21,1000):
                m.r[4]=ident;sp=m.r[29]
                m.run(entry-DELTA,entry+8-DELTA)
                self.assertEqual(m.r[29],sp-0x50);self.assertEqual(m.r[6],0x400000)
                m.r[29]=sp

    def test_canonical_copy_unknown_source_is_bounded_and_terminated(self):
        m=self.machine();dest,src=0x800000,0x800100
        m.put_string(src,b'0123456789abcdef')
        m.write(dest+9,0x5a,1)
        m.r[4:6]=[dest,src];m.run(self.labels['canonical_copy']-DELTA)
        self.assertEqual(m.string(dest),b'01234567')
        self.assertEqual(m.read(dest+9,1),0x5a)

    def test_guards_reject_altered_code_and_overlay_patches_reach_iso(self):
        for va in (*COPY_CALLS,0x1ece98,0x1eb140,0x1eb240):
            bad=bytearray(self.original);bad[va-DELTA]^=1
            with self.assertRaises(ValueError):apply_elf(bytes(bad),self.labels)
        for va in (0x74779c,0x7477b8,0x74d2b0,0x74d580,0x74d6d0):
            bad=bytearray(self.title);bad[va-0x743b80]^=1
            with self.assertRaises(ValueError):apply_title(bytes(bad),self.labels)
        title_report=next(r for r in self.report['overlays'] if r['file']=='TITLE.BIN')
        self.assertEqual(len(title_report['engine_patches']),5)
        for p in title_report['engine_patches']:
            self.assertTrue(any(new.hex()==p['new_hex'] for _,_,new in self.iso_patches))
        profile=next(e for e in self.spec['entries'] if e['id']=='TITLE_PLAYER_SHINOHARA_PROFILE')
        self.assertEqual(len(profile['target_en']),32)
        self.assertIn(profile['target_en'].encode()+b'\0',self.bank)

    def selection(self, mode, index, accepted=1, original=False):
        m=self.machine()
        if original:
            for va in (0x74779c,0x7477b8):
                off=va-0x743b80
                m.write(va,int.from_bytes(self.title[off:off+4],'little'))
        context,selection=0x810000,0x820000
        m.write(selection,mode);m.write(selection+4,index)
        m.write(selection+0x1c,0x76543210)
        m.write(0x754050+index*4,0x10)  # selectable character, native flag check
        scheduled=[]
        def result(value):
            return lambda m:m.r.__setitem__(2,value)
        m.hooks.update({0x7493f0:result(selection),0x748d80:result(accepted),
                        0x749010:lambda m:None,0x74a2b0:lambda m:None,
                        0x2d2990:lambda m:scheduled.append(m.r[4])})
        m.r[4]=context;m.run(0x7476e0-DELTA)
        return m,scheduled,context,selection

    def test_reproduce_question_and_direct_editor_before_selection_fix(self):
        for mode in (0,1,2):
            _,scheduled,_,_=self.selection(mode,0,original=True)
            self.assertEqual(scheduled,[0x747660 if mode==2 else 0x747210])

    def test_selection_skips_question_and_editor_for_all_six_without_extra_input(self):
        table=struct.unpack_from('<7I',self.title,0x74f4d0-0x743b80)
        self.assertEqual(table,(3,2,0,1,4,0x400,5))
        for index in (0,1,2,3,4,6):
            for mode in (0,1,2):
                m,scheduled,context,selection=self.selection(mode,index)
                self.assertEqual(scheduled,[0x746ad0])
                self.assertEqual(m.read(selection+4,4),index)
                self.assertEqual(m.read(selection+0x1c,4),0)
                if mode in (0,1):
                    # Preserve the native callback setup; only entry changes.
                    self.assertEqual([m.read(context+off,4) for off in (0x8c,0x90,0x94)],
                                     [0x747660,0x746ad0,0x7478a0])
            m,scheduled,_,selection=self.selection(0,index,accepted=0)
            self.assertEqual(scheduled,[])
            self.assertEqual(m.read(selection+0x1c,4),0x76543210)

    def test_profile_text_in_native_one_row_title_window(self):
        # Record 0x7509c0 appears in the triples rooted at 0x750ca0.
        # The selected role is printed at 0x74eb30/0x74ec68 through profile
        # 0x751910: window 3, 16x1 cells, draw/step 16, half ASCII.
        raw=self.title[0x751910-0x743b80:0x751920-0x743b80]
        self.assertEqual(raw,bytes.fromhex('03005200930110011010101000000070'))
        m=self.machine();window=0x800000
        m.write(m.r[28]-0x3a78,window);m.write(0x70cde0,0)
        for off,value in {8:0,0x10:raw[6]*raw[10],0x14:raw[7]*raw[11],
                          0x18:raw[8],0x1c:raw[9],0x20:raw[10],
                          0x24:raw[11],0x4c:1}.items():m.write(window+off,value)
        text=next(e['target_en'] for e in self.spec['entries']
                  if e['id']=='TITLE_PLAYER_SHINOHARA_PROFILE')
        # Execute the actual byte-count centering before the print call.
        def strncpy(m):
            raw=m.string(m.r[5])[:m.r[6]].ljust(m.r[6],b'\0')
            for i,c in enumerate(raw):m.write(m.r[4]+i,c,1)
            m.r[2]=m.r[4]
        m.hooks[0x2e53e8]=strncpy
        m.r[16]=0x751910;m.r[20]=0x7509c0
        m.run(0x74eae4-DELTA,0x74eb30-DELTA)
        self.assertEqual(m.read(window+0x28,4),0)
        positions=[]
        for c in text.encode():
            m.r[6]=window
            result=m.run(0x2329cc,(0x232a18,0x232c68))
            self.assertEqual(result,0x232a18)
            positions.append((m.read(window+0x28,4),m.read(window+0x2c,4)))
            m.r[4]=c;m.run(0x230460)
        self.assertEqual(len(positions),32)
        self.assertEqual({y for _,y in positions},{0})
        # Native advance checks the next cell after updating X. At the
        # exact right edge it wraps the cursor AFTER the final visible glyph.
        # NUL ends the string before anything can be drawn on that next row.
        self.assertEqual((m.read(window+0x28,4),m.read(window+0x2c,4)),(0,16))
        from audit_imenu_spacing import glyphs
        import math
        glyph_map,_=glyphs('FONTALL')
        right=max(x+math.ceil((max(px for px,_ in glyph_map[c])+1)*raw[8]/24)
                  for c,(x,_) in zip(text,positions) if c!=' ')
        self.assertLessEqual(right,raw[6]*raw[10])


if __name__=='__main__':unittest.main()
