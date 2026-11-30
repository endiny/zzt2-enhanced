"""Read-only VA disassembly of ELF/MWo3; see docs/names.md for EE caveats."""
import sys,struct,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/python'))
from capstone import *
p=argparse.ArgumentParser();p.add_argument('file');p.add_argument('start',type=lambda s:int(s,0));p.add_argument('end',type=lambda s:int(s,0));a=p.parse_args()
d=Path(a.file).read_bytes();base=0x100000-0x1080 if d[:4]==b'\x7fELF' else struct.unpack_from('<I',d,8)[0]
md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS64|CS_MODE_LITTLE_ENDIAN)
for va in range(a.start,a.end,4):
 raw=d[va-base:va-base+4];i=next(md.disasm(raw,va),None);w=int.from_bytes(raw,'little');s=f'{i.mnemonic} {i.op_str}' if i else '?'
 if w>>26==0x1f:s=f'EE sq r{w>>16&31}, {struct.unpack("<h",raw[:2])[0]:#x}(r{w>>21&31})'
 if w>>26==0x1e:s=f'EE lq r{w>>16&31}, {struct.unpack("<h",raw[:2])[0]:#x}(r{w>>21&31})'
 if w>>26==0x1c:s='EE MMI (raw word; generic Capstone interpretation suppressed)'
 print(f'{va:08x} {w:08x} {s}')

