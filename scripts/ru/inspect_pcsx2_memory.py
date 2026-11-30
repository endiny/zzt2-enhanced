"""Read-only, signature-checked EE RAM capture from the selected PCSX2 process."""
import argparse, ctypes as C, json, hashlib
from ctypes import wintypes as W
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
K=C.WinDLL('kernel32',use_last_error=True)
class Region(C.Structure):
 _fields_=[('base',C.c_void_p),('allocation',C.c_void_p),('allocation_protect',W.DWORD),('size',C.c_size_t),('state',W.DWORD),('protect',W.DWORD),('type',W.DWORD)]
K.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];K.OpenProcess.restype=W.HANDLE
K.CloseHandle.argtypes=[W.HANDLE]
K.VirtualQueryEx.argtypes=[W.HANDLE,C.c_void_p,C.POINTER(Region),C.c_size_t];K.VirtualQueryEx.restype=C.c_size_t
K.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];K.ReadProcessMemory.restype=W.BOOL
K.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];K.QueryFullProcessImageNameW.restype=W.BOOL

def main():
 p=argparse.ArgumentParser();p.add_argument('--pid',type=int,required=True);p.add_argument('--resident-signature',action='store_true');args=p.parse_args()
 handle=K.OpenProcess(0x410,False,args.pid)
 if not handle:raise C.WinError(C.get_last_error())
 try:
  name=C.create_unicode_buffer(32768);length=W.DWORD(len(name))
  if not K.QueryFullProcessImageNameW(handle,0,name,C.byref(length)):raise C.WinError(C.get_last_error())
  if Path(name.value).name.lower()!='pcsx2-qtx64.exe':raise ValueError('The selected process is not PCSX2')
  def read(address,size):
   buf=C.create_string_buffer(size);count=C.c_size_t()
   if not K.ReadProcessMemory(handle,address,buf,size,C.byref(count)) or count.value!=size:return None
   return buf.raw
  stock=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();delta=0xfef80
  signature_va=0x191940
  signature=stock[signature_va-delta:signature_va+64-delta]
  if args.resident_signature:
   spec=json.loads((ROOT/'build/ru_build_spec.json').read_text(encoding='utf-8'))
   elf=(ROOT/'build/ru/executables/SLPS_256.06').read_bytes();segment=spec['resident_segment']
   signature_va=spec['resident_helpers']['entries']['name_copy']
   offset=segment['bank_file_offset']+signature_va-segment['bank_va'];signature=elf[offset:offset+64]
  candidates=[];address=0;large=[]
  while address<0x7fffffffffff:
   info=Region()
   if not K.VirtualQueryEx(handle,address,C.byref(info),C.sizeof(info)):break
   base=info.base or 0;size=info.size
   if info.state==0x1000 and not info.protect&0x101 and size>=4096 and (info.protect&255 in (4,0x40) or (info.protect&255==2 and info.type!=0x1000000)):
    large.append({'base':hex(base),'size':size,'protect':hex(info.protect)})
    # PCSX2 maps a contiguous EE region, sometimes several aliases. Only
    # inspect the known game's code fingerprint inside each large mapping.
    if size>=0x2000000 and read(base+signature_va,len(signature))==signature:candidates.append(base)
   if base+size<=address:break
   address=base+size
  if not candidates:
   # Older PCSX2 can embed EE RAM inside a larger allocation/BSS region.
   # Scan writable large mappings for game code, then verify a second
   # distant function and a live in-range font-table pointer.
   second_va=0x32f230;second=stock[second_va-delta:second_va+64-delta]
   for region in large:
    if int(region['protect'],16)&255 not in (2,4,0x40):continue
    base=int(region['base'],16);size=region['size']
    for offset in range(0,size,4*1024*1024):
     block=read(base+offset,min(4*1024*1024+64,size-offset))
     if block is None:continue
     start=0
     while (found:=block.find(signature,start))>=0:
      ee=base+offset+found-signature_va;start=found+1
      if ee<0 or read(ee+second_va,64)!=second:continue
      pointer=read(ee+0x70cb90,4)
      if pointer and 0<(int.from_bytes(pointer,'little')&0x1fffffff)<0x2000000:candidates.append(ee)
     if candidates:break
    if candidates:break
  out=ROOT/'build/ru/runtime';out.mkdir(parents=True,exist_ok=True)
  report={'pid':args.pid,'process':name.value,'access':'read_only','signature_va':hex(signature_va),'signature_sha256':hashlib.sha256(signature).hexdigest(),'ee_candidates':[hex(x) for x in candidates],'large_regions':large}
  if candidates:
   ram=read(candidates[0],0x2000000)
   if ram is None:raise RuntimeError('The EE mapping became unreadable')
   (out/'ee-memory.bin').write_bytes(ram)
   report['ram_sha256']=hashlib.sha256(ram).hexdigest()
   current=(ROOT/'build/ru/executables/SLPS_256.06').read_bytes()
   report['code_checks']={hex(va):{'stock':ram[va:va+32]==stock[va-delta:va-delta+32],'candidate':ram[va:va+32]==current[va-delta:va-delta+32]} for va in (0x191940,0x193ca0,0x193e38,0x32f100,0x32f164)}
  (out/'memory_access.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
  print(json.dumps({k:v for k,v in report.items() if k!='large_regions'},ensure_ascii=False,indent=2))
  if not candidates:print('No signature-verified EE mapping; no RAM dump created.')
 finally:K.CloseHandle(handle)
if __name__=='__main__':main()
