"""Resident bank loading, heap separation and per-record contextual aliases."""
import io
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from global_text_bank import build_bank, extend_elf, BANK_VA, DELTA
from build_chapter1 import pointer_patch, root_elf_record, prepare, read
from imenu_spacing_patch import apply_imenu_spacing_patch,scaled_helper_code
from inventory_scroll_patch import helper_code as scroll_helper_code,ENTRY as SCROLL_ENTRY,DELTA as SCROLL_DELTA

ROOT=Path(__file__).resolve().parents[1]


def absolute_pair(data, high_va, low_va):
    high=struct.unpack_from('<I',data,high_va-DELTA)[0]&65535
    low=struct.unpack_from('<I',data,low_va-DELTA)[0]&65535
    return (high<<16)+(low if low<32768 else low-65536)


class BankTests(unittest.TestCase):
    def test_inventory_help_never_accepts_a_third_row(self):
        spec=read('translation/dialogue/chapter1_bank.json')
        help_rows=[e for e in spec['entries'] if e['file']=='IMENU.BIN']
        self.assertTrue(help_rows)
        self.assertTrue(all(e['target_en'].count('\n')<2 for e in help_rows))
        row=next(e for e in help_rows if e['id']=='IMENU_HELP@0x0001E4C4')
        row['target_en']='One\nTwo\nThree'
        with self.assertRaisesRegex(ValueError,'two-row profile'):
            prepare(spec)

    def test_bank_builder_actually_applies_inventory_patch(self):
        spec=read('translation/dialogue/chapter1_bank.json')
        self.assertEqual(spec['imenu_spacing_patch'],'scaled_v2')
        _,bank,elf,_,_,report=prepare(spec)
        original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        patched,changes=apply_imenu_spacing_patch(original,report['imenu_helper_va'])
        self.assertEqual(report['imenu_spacing_patch'],'scaled_v2')
        helper=scaled_helper_code(report['imenu_helper_va'])
        at=report['imenu_helper_va']-BANK_VA
        self.assertEqual(bank[at:at+len(helper)],helper)
        ph=struct.unpack_from('<I',elf,28)[0]+128*32
        self.assertEqual(struct.unpack_from('<I',elf,ph+24)[0]&5,5)
        self.assertEqual(report['inventory_color_scroll_patch'],'palette_rows_v1')
        scroll=scroll_helper_code(report['scroll_helper_va'])
        at=report['scroll_helper_va']-BANK_VA
        self.assertEqual(bank[at:at+len(scroll)],scroll)
        self.assertEqual(struct.unpack_from('<I',elf,SCROLL_ENTRY-SCROLL_DELTA)[0],0x08000000|(report['scroll_helper_va']>>2))
        for change in changes:
            start,end=change['offset'],change['offset']+change['capacity']
            self.assertEqual(elf[start:end],patched[start:end])
            self.assertTrue(any(e['id']==change['id'] for e in report['engine_patches']))

    def test_loader_and_bss_clear_leave_bank_intact_and_heap_excludes_it(self):
        original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        entries=[dict(target_en='Original meaning, complete English.\nAnother line.'),dict(target_en='Second contextual response.')]
        bank,addresses=build_bank(entries)
        patched,report=extend_elf(original,bank)
        memory=bytearray(0x1000000)
        ph=struct.unpack_from('<I',patched,28)[0]
        for i in range(129):
            kind,offset,va,_,size,msize,_,_=struct.unpack_from('<8I',patched,ph+i*32)
            if kind==1:
                memory[va:va+msize]=b'\0'*msize
                memory[va:va+size]=patched[offset:offset+size]
        bss_start=absolute_pair(patched,0x10011c,0x100124)
        bss_end=absolute_pair(patched,0x100120,0x100128)
        self.assertEqual(bss_end,BANK_VA)
        memory[bss_start:bss_end]=b'\0'*(bss_end-bss_start)
        self.assertEqual(memory[BANK_VA:BANK_VA+len(bank)],bank)
        for e in entries:
            raw=e['target_en'].encode()
            self.assertEqual(memory[addresses[raw]:addresses[raw]+len(raw)+1],raw+b'\0')
        self.assertEqual(absolute_pair(patched,0x1001d0,0x1001d8),report['heap_start'])
        self.assertEqual(absolute_pair(patched,0x2d031c,0x2d0320),report['heap_start'])
        self.assertEqual(struct.unpack_from('<I',patched,0x33b3b4)[0],report['heap_start'])
        self.assertGreaterEqual(report['heap_start'],BANK_VA+len(bank))

    def test_guard_rejects_unknown_allocator_or_load_segment(self):
        original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        for offset in (0x33b3b4,0x1001d8-DELTA,0x1034):
            bad=bytearray(original);bad[offset]^=1
            with self.assertRaises(ValueError):extend_elf(bytes(bad),b'text\0')

    def test_two_contexts_share_jp_but_receive_separate_english(self):
        raw=bytearray(0x200);raw[:4]=b'MWo3'
        struct.pack_into('<II',raw,8,0x100000,0x40)
        raw[0x100:0x103]='あ'.encode('cp932')+b'\0'
        struct.pack_into('<III',raw,0x80,0x100100,0x100100,0x100100)
        a=dict(id='A',offset=0x100,expected_jp='あ',target_en='Yes.',pointer_offsets=[0x80])
        b=dict(a,id='B',target_en='I see.',pointer_offsets=[0x84])
        bank,addresses=build_bank([a,b])
        patched,refs=pointer_patch(bytes(raw),[a,b],addresses)
        self.assertNotEqual(struct.unpack_from('<I',patched,0x80)[0],struct.unpack_from('<I',patched,0x84)[0])
        self.assertEqual(patched[0x88:],raw[0x88:])
        self.assertEqual(refs,[0x80,0x84])
        with self.assertRaisesRegex(ValueError,'Two translations'):
            pointer_patch(bytes(raw),[a,dict(b,pointer_offsets=[0x80])],addresses)

    def test_commands_and_code_references_are_guarded(self):
        raw=bytearray(0x200);raw[:4]=b'MWo3'
        struct.pack_into('<II',raw,8,0x100000,0x40)
        raw[0x100:0x105]=b'[PL]\0';struct.pack_into('<I',raw,0x80,0x100100)
        entry=dict(id='bad',offset=0x100,expected_jp='[PL]',target_en='Joshua',pointer_offsets=[0x80])
        _,addresses=build_bank([entry])
        with self.assertRaisesRegex(ValueError,'Commands differ'):pointer_patch(bytes(raw),[entry],addresses)


if __name__=='__main__':unittest.main()
