"""Read-only native button glyph lookup/paired-print evidence; no game writes."""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE=Path(__file__).parent;ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tests')]
from news_mips import Machine,DELTA
from test_imenu_scaled_spacing import ScaledSpacingTests

BUTTON_GLYPHS='○△□×←→↑↓◎●▲■'
PAUSE_LABELS=['ＰＡＵＳＥ','ＣＯＮＴＩＮＵＥ','ＥＸＩＴ']
PAUSE_LETTERS=''.join(sorted(set(''.join(PAUSE_LABELS))))
GLYPHS=BUTTON_GLYPHS+PAUSE_LETTERS
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    grid_checks=[]
    for char in GLYPHS:
        raw=char.encode('cp932');m=Machine(elf)
        control,source,charset=0x850000,0x860000,0x870000
        m.put_string(source,raw);m.write(m.r[28]-0x4884,charset);m.write(charset+8,0x193160)
        m.write(control+0xc,15);m.r[4]=raw[0];m.r[19]=control;m.r[18]=source;m.r[17]=0
        m.run(0x193918-DELTA,0x193710-DELTA)
        copied=bytes(m.read(control+0x10+i,1) for i in range(2))
        colors=[m.read(control+0x60+i,1) for i in range(2)]
        assert copied==raw and colors==[15,15] and m.r[17]==2 and m.r[18]==source+2
        grid_checks.append(dict(glyph=char,cp932=raw.hex(),actual_copied_hex=copied.hex(),colors=colors,
            consumed_bytes=2,method='Original classifier+staging copy instructions193918→193710 in isolated Machine.'))
    fonts={}
    for name in ('FONTALL','FONT_IMENU'):
        folder=ROOT/'extracted/jp/archives/ROOT/FONT'
        table=(folder/(name+'.TBL')).read_bytes();data=(folder/(name+'.DAT')).read_bytes()
        entries=[]
        for char in GLYPHS:
            raw=char.encode('cp932');assert len(raw)==2 and raw.decode('cp932')==char
            eu=char.encode('euc_jp');slot=256+(eu[0]-0xa1)*94+eu[1]-0xa1
            expected=struct.unpack_from('<H',table,slot*2)[0]
            m=Machine(elf);m.write(0x70cde0,0);m.write(0x70cb90,0x820000)
            m.mem.update({0x820000+i:c for i,c in enumerate(table)})
            m.r[4]=int.from_bytes(raw,'big');m.run(0x331c00-DELTA)
            if expected!=0xffff:assert m.r[2]==expected
            else:assert char=='◎' and m.r[2]==0xf3
            actual=m.r[2]
            raster=data[32+actual*144:32+(actual+1)*144]
            assert len(raster)==144 and any(raster)
            ink=[(x,y) for y in range(24) for x in range(24) if raster[y*6+x//4]>>(2*(x%4))&3]
            entries.append(dict(glyph=char,cp932=raw.hex(),euc_jp=eu.hex(),table_slot=slot,
                table_offset=slot*2,glyph_index=expected,native_331C00_lookup=m.r[2],
                present=expected!=0xffff,fallback='▲' if expected==0xffff else None,
                ink_bounds=[min(x for x,y in ink),min(y for x,y in ink),max(x for x,y in ink),max(y for x,y in ink)],
                raster_sha256=sha(raster),roundtrip=True))
        fonts[name]=dict(DAT_sha256=sha(data),TBL_sha256=sha(table),entries=entries)
    ScaledSpacingTests.setUpClass();driver=ScaledSpacingTests('test_mode1_and_asymmetric_steps')
    cases=[]
    for name in ('FONTALL','FONT_IMENU'):
        for size in (20,22,24):
            d=driver.driver(name=('FONT\\'+name+'.DAT').encode('ascii'),size=size,step=size)
            available=GLYPHS.replace('◎','')
            text='A'+available+'B';raw=text.encode('cp932')
            positions,_,_=d.print_text(raw);expected=[ord('A'),*[int.from_bytes(c.encode('cp932'),'big') for c in available],ord('B')]
            assert [p[0] for p in positions]==expected
            for i in range(1,len(available)+1):assert positions[i+1][1]-positions[i][1]==size
            queue=d.real_queue(raw)
            assert len(queue)==len(text)
            expected_glyphs=[struct.unpack_from('<H',(ROOT/'extracted/jp/archives/ROOT/FONT'/f'{name}.TBL').read_bytes(),ord('A')*2)[0],
                *[e['glyph_index'] for e in fonts[name]['entries'] if e['present']],
                struct.unpack_from('<H',(ROOT/'extracted/jp/archives/ROOT/FONT'/f'{name}.TBL').read_bytes(),ord('B')*2)[0]]
            assert [q[0] for q in queue]==expected_glyphs
            cases.append(dict(font=name,quad=size,step=size,raw_cp932_hex=raw.hex(),
                native_print_codes=[hex(p[0]) for p in positions],positions=positions,
                real_native_queue_glyphs=[q[0] for q in queue],paired_glyphs_not_split=True,
                full_step_for_each_CP932_glyph=True,method='Actual patched instructions and native glyph queue in isolated Machine, not emulator/game.'))
    spans=[('native_grid_encoding_select',0x192828,0x1928a8),('native_CP932_lead_classifier',0x193160,0x1931a8),
        ('native_grid_pair_classification',0x193918,0x193948),('native_grid_pair_copy',0x193ba8,0x193c20),
        ('native_glyph_lookup',0x331c00,0x331e00),('native_advance',0x32f3e0,0x32f588)]
    spans.extend([('pause_options_arrays',0x3a7f30,0x3a7f70),('pause_array_caller_A',0x1822dc,0x182308),
        ('pause_array_caller_B',0x1826ec,0x18271c),('pause_options_printer',0x183d80,0x183ee0)])
    guards=[dict(name=n,VA_start=s,VA_end_exclusive=e,file_offset=s-DELTA,
        original_hex=elf[s-DELTA:e-DELTA].hex(),sha256=sha(elf[s-DELTA:e-DELTA])) for n,s,e in spans]
    result=dict(ELF_sha256=sha(elf),requested_source_glyphs=GLYPHS,present_allowlist=GLYPHS.replace('◎',''),
        unsupported_original_glyphs='◎',pause_labels=PAUSE_LABELS,pause_unique_fullwidth_letters=PAUSE_LETTERS,
        pause_unique_letter_count=len(PAUSE_LETTERS),fonts=fonts,instruction_roundtrips=cases,
        native_grid_pair_copy_checks=grid_checks,
        pause_original_records=[dict(record_file_offset=at,record_VA=at+DELTA,
            original_record_hex=elf[at:at+32].hex(),text_file_offset=struct.unpack_from('<I',elf,at+4)[0]-DELTA,
            JP=text,cp932=text.encode('cp932').hex()) for at,text in zip((0x2da880,0x2da8a0,0x2da8c0),PAUSE_LABELS)],
        native_guards=guards,active_patch_source=dict(path='scripts/imenu_spacing_patch.py',sha256=sha((ROOT/'scripts/imenu_spacing_patch.py').read_bytes())),
        runtime_verified=False,ISO_written=False,
        risks=['Use CP932 byte lengths, not Unicode codepoint counts, for grid/pointer/buffer/native measurement.',
            'Mixed wrap/truncation/color boundaries must preserve an entire two-byte character.',
            'Mode0 full-width advance for these pairs is stepX, whereas ASCII is half/metric advance.',
            'Existing ASCII-only bank/compiler/validator/readback boundaries all need explicit shared encoding support.',
            'Do not enable arbitrary JP/Unicode; preserve narrow original button/arrow symbols and their original spelling.',
            'This confirms native path under explicit mode0 windows; real game consumers/layout/timing not tested.'])
    (HERE/'evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(fonts=len(fonts),glyphs_per_font=len(GLYPHS),native_lookup_checks=len(GLYPHS)*2,
        mixed_native_print_cases=len(cases),runtime_verified=False)))

if __name__=='__main__':main()
