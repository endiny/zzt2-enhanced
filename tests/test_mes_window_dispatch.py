import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from audit_mes_window_dispatch import trace,QUEUE,SET_STYLE,window_profiles,review_queue
from news_mips import Machine,DELTA


def addiu(rt,rs,imm):return (9<<26)|(rs<<21)|(rt<<16)|(imm&65535)
def jal(address):return (3<<26)|(address>>2)
def overlay(words):
    raw=bytearray(0x40+4*len(words));raw[:4]=b'MWo3'
    struct.pack_into('<II',raw,8,0x700000,4*len(words))
    struct.pack_into('<'+'I'*len(words),raw,0x40,*words)
    return bytes(raw)


class WindowDispatchTests(unittest.TestCase):
    def test_delay_slot_and_multiple_records(self):
        calls=trace(overlay([addiu(4,0,3),addiu(5,0,100),addiu(6,0,200),
                             jal(QUEUE),addiu(7,0,0)]))
        self.assertEqual(calls[0]['channel'],3)
        self.assertEqual(calls[0]['record_addresses'],[100,200])

    def test_explicit_style_is_separate_from_channel(self):
        calls=trace(overlay([jal(SET_STYLE),addiu(4,0,5),addiu(4,0,2),
                             addiu(5,0,100),jal(QUEUE),addiu(6,0,0)]))
        self.assertEqual((calls[0]['channel'],calls[0]['explicit_style']),(2,5))

    def test_unknown_argument_may_terminate_list(self):
        calls=trace(overlay([addiu(4,0,3),addiu(6,0,100),jal(QUEUE),addiu(7,0,0)]))
        self.assertEqual(calls[0]['record_addresses'],[None])

    def test_unknown_call_and_branch_do_not_leak_style(self):
        for barrier in ([jal(0x123400),0],[(4<<26)|1,0]):
            calls=trace(overlay([jal(SET_STYLE),addiu(4,0,5),*barrier,
                                 addiu(4,0,3),addiu(5,0,100),jal(QUEUE),addiu(6,0,0)]))
            self.assertIsNone(calls[0]['explicit_style'])

    def test_signed_address_and_code_boundary(self):
        raw=overlay([(15<<26)|(5<<16)|0x77,addiu(5,5,-0x100),
                     addiu(4,0,3),jal(QUEUE),addiu(6,0,0)])
        self.assertEqual(trace(raw)[0]['record_addresses'],[0x76ff00])
        self.assertEqual(len(trace(raw+struct.pack('<II',jal(QUEUE),0))),1)

    def test_queue_excludes_subtitles_unknown_and_mixed(self):
        kinds=['conversation_channel3','subtitle_channel2','unresolved_consumer','other_or_mixed_channels']
        entries=[dict(unit=str(i),classification=k,evidence=[]) for i,k in enumerate(kinds)]
        candidates=[dict(unit=str(i),file='x',id='MES_001',flags=[]) for i in range(4)]
        result=review_queue(dict(entries=entries,recipe_sha256='x',limitations=[]),dict(candidates=candidates))
        self.assertEqual([r['unit'] for r in result['entries']],['0'])
        self.assertFalse(result['entries'][0]['automatic_reflow_allowed'])

    def test_native_family_zero_constructor_has_two_rows(self):
        elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        profile=window_profiles(elf)[0]
        self.assertEqual((profile['source_columns'],profile['physical_byte_stride'],profile['rows']),(22,44,2))
        m=Machine(elf);font=0x850000
        m.r[4]=font;m.r[5]=profile['profile_va']+0x48
        m.hooks[0x192610]=lambda m:None
        m.run(0x1923b0-DELTA,end=0x192410-DELTA)
        self.assertEqual((m.read(font+0x1074,4),m.read(font+0x1078,4)),(44,2))

    def test_original_police_call_uses_conversation_channel(self):
        elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        raw=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/M2_03_00.BIN').read_bytes()
        m=Machine(elf);base=struct.unpack_from('<I',raw,8)[0]
        m.mem.update({base+i:b for i,b in enumerate(raw)})
        calls=[]
        m.hooks[QUEUE]=lambda m:calls.append(m.r[4:7])
        m.run(0x749ec8-DELTA,end=0x749ee0-DELTA)
        self.assertEqual(calls,[[3,0x772c40,0]])
        found=next(c for c in trace(raw) if c['call_va']==0x749ed8)
        self.assertEqual((found['channel'],found['record_addresses']),(3,[0x772c40]))
        self.assertIsNone(found['explicit_style'])


if __name__=='__main__':unittest.main()
