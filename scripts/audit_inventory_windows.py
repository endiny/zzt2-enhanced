"""Read inventory help window profiles and separate other unbound text types."""
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DELTA=0xfef80


def main():
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    overlay=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/IMENU.BIN').read_bytes()
    manifest=json.loads((ROOT/'manifests/jp.json').read_text(encoding='utf-8'))
    members={Path(r['path']).name:r for r in [*manifest['disc'],*manifest['archives']['ROOT']]}
    for file,data in [('SLPS_256.06',elf),('IMENU.BIN',overlay)]:
        if hashlib.sha256(data).hexdigest()!=members[file]['sha256']:raise ValueError('Original source differs')
    word=lambda data,offset:struct.unpack_from('<I',data,offset)[0]
    # IMENU helper forwards its fourth argument to the native window creator.
    for offset,value in [(0x5200,0x00e0a02d),(0x5258,0x0280202d),(0x5278,0x0c000000|(0x1d0f30>>2))]:
        if word(overlay,offset)!=value:raise ValueError('Help-window forwarding guard differs')
    calls=[]
    for offset in range(0x40,0x40+word(overlay,12),4):
        if word(overlay,offset)==0x0c000000|((0x716280+0x51f0)>>2):
            delay=word(overlay,offset+4)
            if delay>>16==0x2407:calls.append(dict(offset=offset,profile=delay&65535))
    profiles=[]
    for index in sorted({r['profile'] for r in calls}):
        pointer=word(elf,0x2e1560+index*16)
        offset=pointer-DELTA
        enabled,columns,rows,draw_w,draw_h,step_x,step_y,palette=struct.unpack_from('<8i',elf,offset+0x44)
        profiles.append(dict(index=index,descriptor_offset=offset,enabled=enabled,columns=columns,rows=rows,
                             draw_width=draw_w,draw_height=draw_h,step_x=step_x,step_y=step_y,palette=palette))
    spec=json.loads((ROOT/'build/build_spec.json').read_text(encoding='utf-8'))
    entries=[*spec['entries'],*spec['executable_entries']]
    help_entries=[e for e in entries if e['file']=='IMENU.BIN']
    other=[dict(file=e['file'],id=e['id'],kind=e['kind'],rows=e['target_en'].count('\n')+1)
           for e in entries if e.get('kind') in ('inventory_ui','item_description') and e['file']!='IMENU.BIN' and e['target_en'].count('\n')>=2]
    report=dict(help_profiles=profiles,help_creation_calls=calls,help_records=len(help_entries),
                maximum_help_rows=max(e['target_en'].count('\n')+1 for e in help_entries),
                other_long_records=other,other_record_window_binding='not_yet_proven',runtime_verified=False)
    (ROOT/'analysis/chapter1/inventory_window_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('help_creation_calls','other_long_records')},ensure_ascii=False))


if __name__=='__main__':main()
