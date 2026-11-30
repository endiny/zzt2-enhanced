"""Export a PNACH delta from the current RU build to the guarded candidate."""
import argparse,hashlib,json,re,struct
from pathlib import Path
from build_font_probe import ROOT,prepare

def main():
 p=argparse.ArgumentParser();p.add_argument('--crc',required=True,help='CRC observed in the running PCSX2 UI');args=p.parse_args()
 crc=args.crc.upper()
 if not re.fullmatch('[0-9A-F]{8}',crc):raise ValueError('Expected an explicitly observed eight-digit CRC')
 baseline=(ROOT/'build/ru/executables/SLPS_256.06').read_bytes()
 report=json.loads((ROOT/'build/ru_build_report.json').read_text(encoding='utf-8'))
 sha=lambda b:hashlib.sha256(b).hexdigest()
 if sha(baseline)!=report['elf_sha256']:raise ValueError('Baseline ELF differs from the current RU build report')
 parts=prepare();target=parts[4]
 if len(target)!=len(baseline) or len(target)%4:raise ValueError('This exporter only supports equal-size word patches')
 changes=[]
 for off in range(0,len(target),4):
  if target[off:off+4]!=baseline[off:off+4]:changes.append({'va':hex(off+0xfef80),'before':baseline[off:off+4].hex(),'after':target[off:off+4].hex()})
 if not changes:raise ValueError('The candidate already matches the ISO executable; no live patch is needed')
 lines=[f'// RU live candidate for the explicitly observed CRC {crc}.','// Temporary development patch. Do not infer success of a cold ISO boot from it.']
 lines += [f"patch=1,EE,{int(x['va'],16):08X},word,{struct.unpack('<I',bytes.fromhex(x['after']))[0]:08X}" for x in changes]
 out=ROOT/'build/ru/runtime';out.mkdir(parents=True,exist_ok=True)
 (out/f'SLPS-25606_{crc}.pnach').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 (out/'SLPS_256.06.candidate').write_bytes(target)
 manifest={'baseline_elf_sha256':sha(baseline),'target_elf_sha256':sha(target),'baseline_iso_sha256':report['output_sha256'],'running_crc':crc,'changed_words':len(changes),'changes':changes,'runtime_verified':False}
 (out/'live_candidate_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 (out/'candidate_spec.json').write_text(json.dumps(parts[-1],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(f'Exported {len(changes)} code words for CRC {crc}; target ELF SHA-256 {sha(target)}')
if __name__=='__main__':main()
