"""Read-only, signature-verified live PCSX2 EE inspection for the FPS probe."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/ru'))
from inspect_pcsx2_memory import K,Region


def inspect(pid):
    handle = K.OpenProcess(0x410,False,pid)  # QUERY_INFORMATION | VM_READ only
    if not handle:
        raise C.WinError(C.get_last_error())
    try:
        name=C.create_unicode_buffer(32768)
        length=W.DWORD(len(name))
        if not K.QueryFullProcessImageNameW(handle,0,name,C.byref(length)):
            raise C.WinError(C.get_last_error())
        if Path(name.value).name.lower()!='pcsx2-qtx64.exe':
            raise ValueError('Not the selected PCSX2 process')
        def read(address,size):
            buf=C.create_string_buffer(size)
            count=C.c_size_t()
            if not K.ReadProcessMemory(handle,address,buf,size,C.byref(count)) or count.value!=size:
                return None
            return buf.raw
        stock=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        delta=0xFEF80
        # 0x32F230 is modified by the current EN build; use two stable functions.
        signatures={va:stock[va-delta:va-delta+64] for va in (0x191940,0x101000)}
        candidates=[]
        large=[]
        address=0
        while address<0x7FFFFFFFFFFF:
            region=Region()
            if not K.VirtualQueryEx(handle,address,C.byref(region),C.sizeof(region)):
                break
            base,size=region.base or 0,region.size
            if (region.state==0x1000 and not region.protect&0x101 and
                region.protect&255 in (2,4,0x20,0x40) and size>=0x10000):
                large.append((base,size))
                if size>=0x2000000 and all(read(base+va,len(sig))==sig for va,sig in signatures.items()):
                    candidates.append(base)
            if base+size<=address:
                break
            address=base+size
        if not candidates:
            # Only search candidate large EE mappings for the known game's code.
            va=0x191940
            for base,size in large:
                for offset in range(0,size,4*1024*1024):
                    block=read(base+offset,min(4*1024*1024+64,size-offset))
                    if block is None:
                        continue
                    start=0
                    while (found:=block.find(signatures[va],start))>=0:
                        ee=base+offset+found-va
                        start=found+1
                        if ee>=0 and all(read(ee+v,len(sig))==sig for v,sig in signatures.items()):
                            candidates.append(ee)
                if candidates:
                    break
        if not candidates:
            raise ValueError('No EE RAM mapping verified by two JP code signatures')
        ee=candidates[0]
        ram=read(ee,0x2000000)
        if ram is None:
            raise ValueError('EE mapping became unreadable')
        word=lambda va:struct.unpack_from('<I',ram,va)[0]
        sites=(0x1001D0,0x1001D8,0x16E5D0,0x1884E8,0x1884F0,
               0x193CA0,0x199060,0x2CB304,0x2CB314,0x2CB318,0x2CB31C,
               0x43A334,0x48EB80)
        report=dict(pid=pid,process=name.value,access='read_only',ee_base=hex(ee),
                    verified_aliases=[hex(x) for x in candidates],
                    words={f'{va:08X}':f'{word(va):08X}' for va in sites},
                    ram_sha256=hashlib.sha256(ram).hexdigest())
        patch_report=json.loads((ROOT/'build/patches/60fps_report.json').read_text())
        report['compared_prototype_crc']=patch_report['elf_crc']
        patch=ROOT/f'build/patches/SLPS-25606_{patch_report["elf_crc"]}.pnach'
        matches=[]
        differences=[]
        for line in patch.read_text().splitlines():
            if not line.startswith('patch=0,EE,'):
                continue
            _,_,a,kind,v=line.split(',')
            va,value=int(a,16),int(v,16)
            size=4 if kind=='word' else 2
            current=int.from_bytes(ram[va:va+size],'little')
            row=dict(va=f'{va:08X}',expected=f'{value:08X}',actual=f'{current:08X}')
            (matches if current==value else differences).append(row)
        report['prototype_boot_matches']=len(matches)
        report['prototype_boot_differences']=len(differences)
        report['boot_differences']=differences
        gp=0x4929F0
        graphics=word(gp-0x3E70)&0x1FFFFFFF
        if not 0<graphics<0x2000000-0x400:
            raise ValueError('Live graphics pointer outside EE RAM')
        report['graphics_va']=hex(graphics)
        samples=[]
        for _ in range(12):
            raw=read(ee+graphics+0x23C,0x40)
            if raw is None:
                raise ValueError('Graphics state became unreadable')
            samples.append(dict(monotonic=time.monotonic(),
                                fields={f'{offset:03X}':struct.unpack_from('<I',raw,offset-0x23C)[0]
                                        for offset in (0x23C,0x240,0x244,0x248,0x24C,0x250,0x254,0x258,0x268)}))
            time.sleep(.04)
        report['graphics_samples']=samples
        out=ROOT/'build/runtime/fps60'
        out.mkdir(parents=True,exist_ok=True)
        (out/'ee-memory.bin').write_bytes(ram)
        (out/'live_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        return {k:v for k,v in report.items() if k!='boot_differences'}
    finally:
        K.CloseHandle(handle)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pid',type=int,required=True)
    print(json.dumps(inspect(parser.parse_args().pid),ensure_ascii=False,indent=2))
