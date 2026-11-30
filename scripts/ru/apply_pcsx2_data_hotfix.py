"""Apply an explicit before/after data manifest to a signature-verified paused EE.

No code-cache changes, no emulator configuration writes, no process injection.
The user must pause the emulator before running this command.
"""
import argparse,ctypes as C,json,time
from ctypes import wintypes as W
from pathlib import Path
from inspect_pcsx2_memory import K,ROOT
K.WriteProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];K.WriteProcessMemory.restype=W.BOOL

def main():
 p=argparse.ArgumentParser();p.add_argument('plan',type=Path);args=p.parse_args()
 plan=json.loads(args.plan.read_text(encoding='utf-8'));base=int(plan['ee_base'],16)
 if not plan['kind'].startswith('data_only_'):raise ValueError('Code patches must use the emulator PNACH mechanism')
 handle=K.OpenProcess(0x438,False,plan['pid'])
 if not handle:raise C.WinError(C.get_last_error())
 try:
  name=C.create_unicode_buffer(32768);n=W.DWORD(len(name))
  if not K.QueryFullProcessImageNameW(handle,0,name,C.byref(n)) or Path(name.value).name.lower()!='pcsx2-qtx64.exe':raise ValueError('Not the selected PCSX2 process')
  def read(va,size):
   b=C.create_string_buffer(size);n=C.c_size_t()
   if not K.ReadProcessMemory(handle,base+va,b,size,C.byref(n)) or n.value!=size:raise C.WinError(C.get_last_error())
   return b.raw
  def write(va,data):
   n=C.c_size_t();b=C.create_string_buffer(data)
   if not K.WriteProcessMemory(handle,base+va,b,len(data),C.byref(n)) or n.value!=len(data):raise C.WinError(C.get_last_error())
   if read(va,len(data))!=data:raise RuntimeError('Hotfix readback failed')
  elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();delta=0xfef80
  for va in (0x191940,0x32f230):
   if read(va,64)!=elf[va-delta:va-delta+64]:raise ValueError('EE signature mismatch')
  operations=[]
  for op in plan['writes']:
   va=int(op['va'],16);old=bytes.fromhex(op['before']);new=bytes.fromhex(op['after'])
   if len(old)!=len(new) or not 0x600000<=va<va+len(new)<=0x2000000:raise ValueError('Invalid EE data write')
   if len(new)>8192:raise ValueError('Data write exceeds this tool limit')
   if read(va,len(old))!=old:raise ValueError(f'Stale expected data at {va:x}')
   operations.append((va,old,new))
  log=ROOT/'build/ru/runtime'/('applied-'+args.plan.stem+'.json')
  result=dict(plan,status='prepared',unix_time=time.time());log.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
  applied=[]
  try:
   for va,old,new in operations:
    applied.append((va,old));write(va,new)
  except Exception:
   for va,old in reversed(applied):
    if read(va,len(old))!=old:write(va,old)
   result['status']='rolled_back';log.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');raise
  result['status']='applied_and_readback_verified';log.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
  print(f'Applied {len(operations)} data writes / {sum(len(n) for _,_,n in operations)} bytes. ISO and code unchanged.')
 finally:K.CloseHandle(handle)
if __name__=='__main__':main()
