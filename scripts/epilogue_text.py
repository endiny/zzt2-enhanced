"""Ending fragments: dynamic-name wrapping, page bounds and native ASCII output."""
import re
import struct
from imenu_spacing_patch import Assembler, DELTA

MODE = 'ascii_v1'
COMMAND = re.compile(r'\[(?:PIL|PIF),[1-5]\]')


def expanded(text):
    return COMMAND.sub('X'*16, text)


def wrap(text, columns=46, rows=3):
    lines, current = [], ''
    for word in text.split():
        trial = (current+' '+word).strip()
        if len(expanded(trial)) > columns:
            if not current or len(expanded(word)) > columns:
                raise ValueError('Epilogue word exceeds its window')
            lines.append(current); current = word
        else:
            current = trial
    if current: lines.append(current)
    if not lines or len(lines) > rows:
        raise ValueError('Epilogue fragment exceeds its row budget')
    return '\n'.join(lines)


def helper_code(address):
    a = Assembler(); a.at(address)
    a.i(9,29,29,-0x20); a.i(63,31,29,16); a.i(63,16,29,0)
    a.i(36,3,4,0); a.i(9,16,0,1)
    a.i(11,5,3,0x81); a.branch(5,5,0,'single'); a.emit(0)
    a.i(11,5,3,0xa0); a.branch(5,5,0,'pair'); a.emit(0)
    a.i(11,5,3,0xe0); a.branch(5,5,0,'single'); a.emit(0)
    a.label('pair'); a.i(36,5,4,1); a.r(0,3,0,3,8)
    a.r(0x25,4,3,5); a.branch(4,0,0,'draw'); a.i(9,16,0,2)
    a.label('single'); a.move(4,3)
    a.label('draw'); a.jump(0x32f230,True); a.emit(0)
    a.move(2,16); a.i(55,31,29,16); a.i(55,16,29,0)
    a.r(8,0,31); a.i(9,29,29,0x20); a.resolve()
    return b''.join(struct.pack('<I',a.blocks[p]) for p in sorted(a.blocks))


def apply(data, address):
    result=bytearray(data); patches=[]
    def change(va,old,new):
        off=va-DELTA
        if result[off:off+len(old)]!=old or len(new)!=len(old):
            raise ValueError('Epilogue instruction guard differs')
        result[off:off+len(old)]=new
        patches.append(dict(id=f'epilogue_{va:x}',offset=off,capacity=len(old),
                            old_hex=old.hex(),new_hex=new.hex()))
    # Match US native viewport: Y62, height320,20-unit line step.
    for va in [0x3485c0,0x3486dc]:
        change(va,struct.pack('<I',0x24060052),struct.pack('<I',0x2406003e))
    for va in [0x3485cc,0x3486e8]:
        change(va,struct.pack('<I',0x24080108),struct.pack('<I',0x24080140))
    for va in [0x3485fc,0x348718]:
        change(va,bytes.fromhex('2d288000'),struct.pack('<I',0x24050014))
    va=0x348848; old=bytes.fromhex('0000239201002292001a03008cbc0c0c2520620002001026')
    a=Assembler();a.at(va);a.jump(address,True);a.move(4,17)
    a.r(0x21,16,16,2)
    while a.pc<0x348860:a.emit(0)
    a.resolve();new=b''.join(struct.pack('<I',a.blocks[p]) for p in sorted(a.blocks))
    change(va,old,new)
    return bytes(result),patches


def audit_pages(original, entries):
    """Conservative bound: choose the longest possible alternative at each slot."""
    texts={}
    units=0
    for entry in entries:
        if entry.get('kind')!='epilogue_fragment':continue
        text=entry['target_en'];units+=1
        if len(expanded(text).encode('ascii'))+1>512:
            raise ValueError('Epilogue expanded fragment exceeds native512-byte buffer')
        if any(len(expanded(line))>46 for line in text.split('\n')):
            raise ValueError('Epilogue line exceeds reserved-name budget')
        for ref in entry['pointer_offsets']:texts[ref-4+DELTA]=text
    if units!=311:raise ValueError('Epilogue translation set is incomplete')
    starts=struct.unpack_from('<13I',original,0x4533c0-DELTA)
    routes=[]
    for n,start in enumerate(starts):
        end=starts[n+1] if n+1<len(starts) else 0x4533c0
        page={};pages=[]
        for va in range(start,end,12):
            flag,slot,record=struct.unpack_from('<3I',original,va-DELTA)
            if flag in (0xffffffff,0xfffffffe):
                if page:pages.append(sum(page.values()));page={}
                if flag==0xffffffff:break
                continue
            if not record:continue
            if record in texts:
                rows=texts[record].count('\n')+1
            else:
                pointer=struct.unpack_from('<I',original,record-DELTA+4)[0]-DELTA
                if not 0<=pointer<len(original) or original[pointer]!=0:
                    raise ValueError('Untranslated nonempty epilogue record')
                rows=1
            page[slot]=max(page.get(slot,0),rows)
        if page:pages.append(sum(page.values()))
        if any(v>16 for v in pages):raise ValueError('Epilogue page exceeds16rows')
        routes.append(dict(route=n,page_row_upper_bounds=pages))
    return dict(units=units,routes=routes,maximum_rows=max(v for r in routes for v in r['page_row_upper_bounds']),
                name_reservation_bytes=16,buffer_bytes=512,runtime_verified=False)
