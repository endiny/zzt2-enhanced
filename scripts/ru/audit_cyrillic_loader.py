"""Dump JP font-loader evidence. Capstone does not decode R5900 reliably."""
import hashlib,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/python'))
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,CS_MODE_LITTLE_ENDIAN
RANGES=[(0x3300f0,0x330650),(0x330650,0x330718),(0x331eb0,0x331fb8),(0x340520,0x3405d8),(0x2c93d0,0x2c9630),(0x2d01d0,0x2d02b0),(0x331550,0x331624)]
def main():
 data=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
 md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN);md.skipdata=True
 lines=['WARNING: DSP/MSA mnemonics and .byte are NOT valid R5900 evidence; inspect raw words.']
 for start,end in RANGES:
  lines.append(f'\nVA {start:08x}..{end:08x}; file {start-0xfef80:08x}..{end-0xfef80:08x}')
  for ins in md.disasm(data[start-0xfef80:end-0xfef80],start):
   lines.append(f'{ins.address:08x} file {ins.address-0xfef80:08x} raw {ins.bytes.hex()}: {ins.mnemonic} {ins.op_str}')
 out=ROOT/'analysis/ru/font';out.mkdir(parents=True,exist_ok=True)
 (out/'jp_loader_code.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 report={'source_elf_sha256':hashlib.sha256(data).hexdigest(),'fixed_3481_limit_found_in_examined_loader':False,'runtime_verified':False,'ranges_va':RANGES,'pair_conversion':{}}
 for count in (3481,3547):
  pairs=((count+1)&~1)//2
  report['pair_conversion'][str(count)]={'pair_count':pairs,'glyph_slots_read':pairs*2,'extra_slot_bytes':(pairs*2-count)*144}
 (out/'jp_loader_audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
