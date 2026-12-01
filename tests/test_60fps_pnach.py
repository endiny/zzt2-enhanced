"""Execute JP timing hooks and check fail-closed PNACH export boundaries."""
import copy
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(ROOT/'tests'))
from prepare_60fps_pnach import crc, jump, memory_writes, overlay_conditions, prepare, DELTA
from news_mips import Machine


class FpsProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.elf = (ROOT/'build/executables/SLPS_256.06').read_bytes()
        cls.report = json.loads((ROOT/'build/build_report.json').read_text())
        cls.recipe = json.loads((ROOT/'translation/patches/en/60fps/transfer.json').read_text())
        cls.manifest = json.loads((ROOT/'manifests/jp.json').read_text())
        cls.writes, cls.scratch = memory_writes(cls.elf, cls.report['bank']['heap_start'])

    def machine(self):
        m = Machine(self.elf)
        for va, word in self.writes.items():
            m.write(va,word)
        return m

    def test_dialogue_gate_updates_once_per_two_calls_without_stack_leak(self):
        m = self.machine()
        actor = 0xA00000
        m.write(actor+0x198,2)
        original_sp = m.r[29]
        processed = 0
        for _ in range(120):
            m.r[4] = actor
            m.r[29] = original_sp
            m.r[31] = 0xDEAD00
            stop = m.run(0x193CA0-DELTA,(0x193CA8-DELTA,0xDEAD00-DELTA))
            if stop == 0x193CA8-DELTA:
                processed += 1
                self.assertEqual(m.r[29],original_sp-0x90)
                self.assertEqual(m.read(original_sp-0x20,8),0xDEAD00)
            else:
                self.assertEqual(m.r[29],original_sp)
        self.assertEqual(processed,60)

    def test_choice_and_null_do_not_read_or_skip_normal_update(self):
        m = self.machine()
        for actor,speed in [(0,0),(0xA00000,1),(0xA00000,3)]:
            m.write(actor+0x198,speed)
            for _ in range(3):
                m.r[4] = actor
                m.run(0x193CA0-DELTA,0x193CA8-DELTA)
            self.assertEqual(m.read(self.scratch['dialogue_timer'],4),0)

    def test_animation_tail_hook_doubles_argument_and_preserves_return(self):
        for site,target in [(0x144D50,0x327900),(0x144D80,0x327660),
                            (0x145278,0x327900),(0x1F68FC,0x327900),
                            (0x1F6B84,0x327900),(0x24E8D4,0x327900)]:
            m = self.machine()
            for value in (0,1,30,120):
                seen = []
                m.r[6] = value
                m.hooks[target] = lambda cpu:seen.append((cpu.r[6],cpu.r[31]))
                m.run(site-DELTA,site+8-DELTA)
                self.assertEqual(seen,[(value*2,site+8)])

    def test_native_jp_script_wait_is_doubled_before_storage(self):
        rows = {r['va']:r for r in self.recipe['records'] if r['file']=='SLPS_256.06'}
        for frames in (1,2,30,120):
            m = self.machine()
            for va in (0x1884E8,0x1884F0):
                m.write(va,rows[va]['after'])
            thread = 0xA10000
            m.write(m.r[28]-0x48D8,thread)
            m.r[4] = frames
            m.run(0x1884E4-DELTA,0x1884F8-DELTA)
            self.assertEqual(m.read(thread+0x14,4),frames*2)
            self.assertEqual(m.r[3],1)

    def test_voiced_dialogue_scales_explicit_and_default_intervals(self):
        for start,field,default in [(0x199060,0x161E,0x8AFC),(0x199090,0x15F0,0x8AF8)]:
            for value in (0,1,30,120,-1):
                m=self.machine()
                signed_default=default-65536
                m.write(m.r[28]+signed_default,45)
                m.r[4]=value
                m.run(start-DELTA)
                self.assertEqual(m.read(0x3E0000+field,2),90 if value<0 else value*2)

    def test_scratch_is_outside_text_bank_and_all_heap_starts_move(self):
        heap = self.report['bank']['heap_start']
        self.assertEqual(self.scratch['base'],heap)
        self.assertLessEqual(self.scratch['end'],heap+0x1000)
        m = self.machine()
        for hi,low in [(0x1001D0,0x1001D8),(0x2D031C,0x2D0320)]:
            h = m.read(hi,4)&65535
            l = m.read(low,4)&65535
            self.assertEqual((h<<16)+(l if l<32768 else l-65536),heap+0x1000)
        self.assertEqual(m.read(0x43A334,4),heap+0x1000)

    def test_export_refuses_incomplete_without_developer_override(self):
        with self.assertRaisesRegex(ValueError,'incomplete'):
            prepare(self.recipe,self.report,self.manifest)

    def test_crc_and_wrong_version_rejection(self):
        self.assertEqual(crc(b'\x01\0\0\0\x03\0\0\0x'),2)
        broken = copy.deepcopy(self.recipe)
        broken['target_elf_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'Unsupported translated ELF'):
            prepare(broken,self.report,self.manifest,True)

    def test_wrong_expected_instruction_rejects_export(self):
        broken = copy.deepcopy(self.recipe)
        broken['records'][0]['before'] ^= 1
        with self.assertRaisesRegex(ValueError,'guard/conflict'):
            prepare(broken,self.report,self.manifest,True)

    def test_overlay_name_conditions_cover_every_write(self):
        commands = overlay_conditions('M1_01_00.BIN',0x743B80,80)
        for i,line in enumerate(commands):
            raw = int(line.split(',')[2],16)
            self.assertEqual(raw>>16&255,80+len(commands)-i-1)
        self.assertEqual(len(commands),7)

    def test_emitted_conditions_do_not_patch_a_different_loaded_overlay(self):
        text,report=prepare(self.recipe,self.report,self.manifest,True)
        commands=[]
        for line in text.splitlines():
            if line.startswith('patch=1,'):
                parts=line.split(',')
                self.assertEqual(parts[3],'extended')
                commands.append((int(parts[2],16),int(parts[4],16)))
        expected={}
        for row in self.recipe['records']:
            if row['file']!='SLPS_256.06':
                expected.setdefault(row['file'],{})[row['va']]=row['after']
        for name in list(expected)+['UNRELATED.BIN']:
            m=Machine(b'')
            for file in expected:
                data=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/file).read_bytes()
                base=struct.unpack_from('<I',data,8)[0]
                m.put_string(base+0x20,name.encode('ascii'))
            seen={}
            i=0
            while i<len(commands):
                address,value=commands[i]
                if address>>28==0xE:
                    if m.read(value,2)!=(address&65535):
                        i+=(address>>16&255)
                else:
                    self.assertEqual(address>>28,2)
                    seen[address&0x0FFFFFFF]=value
                i+=1
            self.assertEqual(seen,expected.get(name,{}))

    def test_float_spline_and_camera_stubs_execute_correct_arithmetic(self):
        def execute(site, floats, stop):
            regs = [0]*32
            result = list(floats)+[0.0]*(32-len(floats))
            pc, delayed, stored = site, None, []
            for _ in range(40):
                if pc == stop:
                    return result,stored
                word = self.writes.get(pc,struct.unpack_from('<I',self.elf,pc-DELTA)[0]
                                       if DELTA<=pc<len(self.elf)+DELTA else 0)
                op,rs,rt = word>>26, word>>21&31, word>>16&31
                pending,delayed = delayed,None
                if not word:
                    pass
                elif op==2:
                    delayed=(word&0x3FFFFFF)*4
                elif op==15:
                    regs[rt]=(word&65535)<<16
                elif op==17 and rs==4:
                    result[word>>11&31]=struct.unpack('<f',struct.pack('<I',regs[rt]))[0]
                elif op==17 and rs==16:
                    fs,fd,fn=word>>11&31,word>>6&31,word&63
                    self.assertIn(fn,(0,2))
                    value=result[fs]+result[rt] if fn==0 else result[fs]*result[rt]
                    result[fd]=struct.unpack('<f',struct.pack('<f',value))[0]
                elif op==57:
                    stored.append(result[rt])
                else:
                    self.fail(f'Unexpected instruction {word:08X}')
                pc=pending if pending is not None else pc+4
            self.fail('Stub did not return')
        for site,fs,ft,stop in [(0x104084,0,1,0x104094),
                                (0x1043FC,1,0,0x10440C),
                                (0x1044AC,1,0,0x1044BC),
                                (0x105154,1,0,0x10515C)]:
            f=[3.,-4.]
            _,stored=execute(site,f,stop)
            self.assertEqual(stored,[f[fs]*f[ft]/2])
        for site in (0x1748BC,0x17B3F4):
            _,stored=execute(site,[4.,100.],site+8)
            self.assertEqual(stored,[102.])


if __name__ == '__main__':
    unittest.main()
