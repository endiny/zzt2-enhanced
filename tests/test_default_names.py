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

    def test_character_row_uses_its_id_with_stale_editor_selection(self):
        m=self.machine();self.initialize(m)
        m.write(0x7558a0,0)
        original_sp=m.r[29]
        for ident in range(6):
            m.r[4]=ident
            m.run(0x74de60-DELTA,0x74de68-DELTA)
            self.assertEqual(m.r[29],original_sp-0x80)
            for selector in (0,1):
                m.r[4]=selector
                m.run(self.labels['title_row_name']-DELTA)
                self.assertEqual(m.r[2],m.read(0x405eac+ident*20+selector*4,4))
            m.r[29]=original_sp

    def test_epilogue_slot_translates_only_surname_argument(self):
        m=self.machine();self.initialize(m)
        observed=[]
        m.hooks[0x2e47b0]=lambda m:observed.append(tuple(m.r[4:12]))
        for ident in range(6):
            raw=bytes(m.read(self.labels['prefix']+ident*9+i,1) for i in range(9))
            for i,b in enumerate(raw):m.write(0x810000+i,b,1)
            m.r[4:12]=[0x820000,0x820100,0x810000,26,12,1,15,19]
            m.run(self.labels['epilogue_slot_name']-DELTA)
            self.assertEqual(observed[-1][2],m.read(0x405ea8+ident*20,4))
            self.assertEqual(observed[-1][:2],(0x820000,0x820100))
            self.assertEqual(observed[-1][3:],(26,12,1,15,19))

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
        self.assertEqual(len(title_report['engine_patches']),10)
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
        m=self.machine()
        font=[16,16];step=[16,16];position=[0,0];draws=[]
        m.hooks[0x32f2e0]=lambda m:font.__setitem__(slice(None),m.r[4:6])
        m.hooks[0x32f2a0]=lambda m:step.__setitem__(slice(None),m.r[4:6])
        m.hooks[0x32f620]=lambda m:position.__setitem__(slice(None),m.r[4:6])
        m.hooks[0x32f100]=lambda m:draws.append((m.string(m.r[4]),font[:],step[:],position[:]))
        texts=[b'College Sophomore (Murder Suspect)',b'Taxi Driver, Three Job Changes',
               b'First-Year Student, Tomisaka Commercial High School',b'Amnesiac  ???',
               b'A Man Who Survived a Disaster',b'Student with a Part-Time Job (Male, 22)']
        for text in texts:
            m.put_string(0x810000,text);m.r[4]=0x810000
            sp=m.r[29];m.run(self.labels['title_profile_fit']-DELTA)
            actual,quad,advance,pos=draws[-1]
            self.assertEqual(actual,text)
            self.assertEqual(quad[1],16);self.assertEqual(advance[1],16)
            self.assertEqual(pos[1],0)
            self.assertGreaterEqual(pos[0],0)
            self.assertLessEqual(pos[0]+(len(text)-1)*(advance[0]//2)+quad[0],256)
            self.assertEqual(font,[16,16]);self.assertEqual(step,[16,16]);self.assertEqual(m.r[29],sp)


if __name__=='__main__':unittest.main()
