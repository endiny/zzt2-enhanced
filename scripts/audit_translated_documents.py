"""Execute native paging against the seven currently built EN documents."""
import json
from pathlib import Path

from audit_native_pages import page_count,copy_page,DELTA

ROOT=Path(__file__).resolve().parents[1]


def main():
    report=json.loads((ROOT/'build/build_report.json').read_text(encoding='utf-8'))
    spec=json.loads((ROOT/'build/build_spec.json').read_text(encoding='utf-8'))
    elf=(ROOT/'build/executables/SLPS_256.06').read_bytes()
    flat=bytearray(elf)
    bank=report['bank'];start=bank['bank_va']-DELTA;size=bank['bank_bytes'];file_offset=bank['bank_file_offset']
    flat.extend(b'\0'*max(0,start+size-len(flat)))
    flat[start:start+size]=elf[file_offset:file_offset+size]
    rows=[]
    for entry in spec['executable_entries']:
        if entry.get('kind')!='documents':continue
        record=entry['pointer_offsets'][0]-4+DELTA
        count=page_count(flat,record)
        sizes=[len(copy_page(flat,record,i))+1 for i in range(count)]
        if not sizes:raise ValueError('Document has no native pages')
        rows.append(dict(id=entry['id'],pages=count,max_page_bytes_with_nul=max(sizes),
                         over_419=any(n>419 for n in sizes),page_bytes=sizes,runtime_verified=False))
    out=ROOT/'analysis/chapter1/translated_document_page_audit.json'
    out.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(rows,ensure_ascii=False))
    if any(r['over_419'] for r in rows):raise ValueError('Translated page exceeds native 0x1A3-byte buffer')


if __name__=='__main__':main()
