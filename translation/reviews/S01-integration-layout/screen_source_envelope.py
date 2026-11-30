"""Screen current PO against source rows; deliberately does not approve profiles."""
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE=Path(__file__).parent
ROOT=HERE.parents[2]

def measure_plain(text):
    """Native 193520 plain CP932 path: byte units and unusual odd rounding."""
    rows=text.split('\n')
    units=[len(row.encode('cp932')) for row in rows]
    maximum=max(units)
    return dict(row_byte_units=units, rows=len(rows), measured_width=maximum//2+2*(maximum&1))

def main():
    src=HERE/'source_consumer_evidence.json'
    data=json.loads(src.read_text(encoding='utf-8'))
    rows=[]
    for record in data['records']:
        jp=record['jp'];en=record['target_en_from_current_PO']
        plain=en.isascii() and not any(c in jp+en for c in '[%\r\t')
        j=jp.split('\n');e=en.split('\n')
        equal_lf=len(j)==len(e)
        counts=equal_lf and all(len(b)<=len(a) for a,b in zip(j,e))
        jm=measure_plain(jp) if plain else None
        em=measure_plain(en) if plain else None
        smaller_measure=plain and em['measured_width']<=jm['measured_width']
        known=bool(record['direct_record_argument_calls'])
        screen_pass=plain and equal_lf and counts and smaller_measure and known
        rows.append(dict(po_id=record['po_id'],local_id=record['local_id'],
            record_offset=record['record_offset'],jp=jp,en_from_current_PO=en,
            plain_command_free_ascii=plain,identical_explicit_LF_count=equal_lf,
            JP_row_glyph_counts=list(map(len,j)),EN_row_glyph_counts=list(map(len,e)),
            EN_glyph_counts_no_greater=counts,native_plain_measure_JP=jm,
            native_plain_measure_EN=em,native_measure_no_greater=smaller_measure,
            consumer_reference_known=known,screen_pass_not_profile_approval=screen_pass,
            layout_status='conditional_candidate_font_window_and_timing_pending' if screen_pass else 'hold',
            timing='unknown',runtime_verified=False))
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    spans=[('message_varargs',0x1993a0,0x1995b8),('choice_prompt_wrapper',0x1d43f0,0x1d4400),
        ('choice_prompt_store',0x1d2bf0,0x1d2c70),('choice_measure_full',0x193520,0x1936d0),
        ('choice_constructor',0x1d35d0,0x1d3740),('choice_render',0x1d4000,0x1d41a0),
        ('record_queue_submit',0x1945a0,0x194670),('grid_fragment_print',0x1919f0,0x191b30),
        ('native_advance',0x32f3e0,0x32f588),('native_glyph_quad',0x331910,0x331bf0)]
    guards=[dict(name=name,VA_start=start,VA_end_exclusive=end,file_offset=start-0xfef80,
        original_hex=elf[start-0xfef80:end-0xfef80].hex(),
        sha256=hashlib.sha256(elf[start-0xfef80:end-0xfef80]).hexdigest()) for name,start,end in spans]
    result=dict(source_evidence_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        PO_catalog_sha256=data['po_catalog_sha256'],original_ELF_sha256=data['ELF_sha256'],
        records=rows,native_instruction_guards=guards,
        summary=dict(records=len(rows),screening_candidates=sum(r['screen_pass_not_profile_approval'] for r in rows),
            approved_layouts=0,consumer_reference_unknown=sum(not r['consumer_reference_known'] for r in rows)),
        proof_limits=['This is screening, not runtime-fit or a profile assertion.',
            '193520 models byte-based measurement only for command-free CP932 strings; not raster extents.',
            'Equal glyph counts do not prove actual advance under active scaled_v2 FONT_IMENU.',
            'Font/encoding/window step/quad/template and automatic/manual timing still need binding.',
            'Choice group completeness must be retained; one candidate option does not approve its menu.'])
    (HERE/'source_envelope_screening.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['summary']))

if __name__=='__main__':main()
