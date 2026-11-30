from pathlib import Path
import struct
b=Path("extracted/jp/archives/ROOT/OVERLAY/DISC/ATLAS.BIN").read_bytes();base=struct.unpack_from("<I",b,8)[0]
r="zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split()
def d(w,pc):
 op=w>>26;rs=r[w>>21&31];rt=r[w>>16&31];rd=r[w>>11&31];im=w&65535;si=im if im<32768 else im-65536
 if op in (2,3):return ("j" if op==2 else "jal")+" "+hex((pc+4)&0xf0000000|(w&0x3ffffff)*4)
 if op==0:
  fn=w&63
  if fn in (0,2,3):return {0:"sll",2:"srl",3:"sra"}[fn]+f" {rd},{rt},{w>>6&31}"
  return {8:"jr",9:"jalr",0x21:"addu",0x23:"subu",0x25:"or",0x2b:"sltu",0x2d:"daddu",0x2a:"slt"}.get(fn,"SPECIAL"+hex(fn))+f" {rd},{rs},{rt}"
 if op in (4,5,6,7):return ["beq","bne","blez","bgtz"][op-4]+f" {rs},{rt},"+hex(pc+4+si*4)
 if op==15:return f"lui {rt},{hex(im)}"
 if op in (9,10,11,12,13,14):return {9:"addiu",10:"slti",11:"sltiu",12:"andi",13:"ori",14:"xori"}[op]+f" {rt},{rs},{hex(si)}"
 if op in (0x20,0x21,0x23,0x24,0x25,0x28,0x29,0x2b,0x31,0x39,0x37,0x3f):return {0x20:"lb",0x21:"lh",0x23:"lw",0x24:"lbu",0x25:"lhu",0x28:"sb",0x29:"sh",0x2b:"sw",0x31:"lwc1",0x39:"swc1",0x37:"ld",0x3f:"sd"}[op]+f" {rt},{si}({rs})"
 return hex(w)
def dump(lo,hi):
 for pc in range(lo,hi,4):
  w=struct.unpack_from("<I",b,pc-base)[0]; print(hex(pc),hex(w),d(w,pc))
if __name__=="__main__":
 import sys
 for pair in sys.argv[1:]:
  lo,hi=map(lambda x:int(x,16),pair.split(":"));dump(lo,hi)
