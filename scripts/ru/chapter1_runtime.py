"""Resident RU helpers: display-time names and command-aware choice metrics."""
import struct
from mips_asm import Assembler
from resident_text_bank import BANK_VA, DELTA, align


def name_pairs(records, glossary):
    pairs={}
    for r in records:
        jp=r['jp']
        if not jp:continue
        key=jp['surname']+' '+jp['given']
        if key not in glossary:continue
        given,surname=glossary[key].rsplit(' ',1)
        for source,target in ((jp['surname'],surname),(jp['given'],given)):
            if source in pairs and pairs[source]!=target:raise ValueError(('Ambiguous name',source))
            pairs[source]=target
    return sorted(pairs.items())


def append_helpers(bank, addresses, pairs, original, engine):
    data=bytearray(bank)
    # Source keys are separate from translated output. No save/runtime name
    # record is modified. Exact equality preserves player-entered names.
    mapping=[]
    for source,target in pairs:
        ptr=BANK_VA+len(data);data.extend(source.encode('cp932')+b'\0')
        mapping.append((ptr,addresses[target.encode('cp932')]))
    while len(data)%4:data.append(0)
    table=BANK_VA+len(data)
    for src,dst in mapping:data.extend(struct.pack('<II',src,dst))
    data.extend(bytes(8));text_end=BANK_VA+len(bank)
    start=BANK_VA+align(len(data),16);data.extend(bytes(start-BANK_VA-len(data)))
    a=Assembler();a.at(start);a.label('name_copy')
    a.address(8,table)
    a.label('next_name');a.i(35,9,8,0)
    a.branch(4,9,0,'copy');a.move(10,5)
    a.label('compare');a.i(36,11,9,0);a.i(36,12,10,0)
    a.branch(5,11,12,'mismatch');a.i(9,9,9,1)
    a.branch(4,11,0,'matched');a.i(9,10,10,1)
    a.jump('compare');a.emit(0)
    a.label('mismatch');a.jump('next_name');a.i(9,8,8,8)
    a.label('matched');a.i(35,5,8,4)
    a.label('copy');a.jump(0x2e4e30);a.emit(0)
    a.label('choice_entry')
    a.address(8,BANK_VA);a.r(0x2b,8,6,8)
    a.branch(5,8,0,'stock');a.address(9,text_end)
    a.r(0x2b,8,6,9);a.branch(4,8,0,'stock');a.emit(0)
    a.jump('choice_clone');a.emit(0)
    a.label('stock');a.jump(engine['choice_measure']['entries']['choice_measure']);a.emit(0)
    a.label('char_width')
    a.i(9,29,29,-32);a.i(63,31,29,16)
    a.jump(0x1927c0,True);a.emit(0)
    a.i(43,2,29,0);a.i(36,4,19,0)
    a.branch(4,2,0,'metric');a.emit(0)
    a.r(0,4,0,4,8);a.i(36,8,19,1);a.r(0x25,4,4,8)
    a.label('metric');a.jump(engine['entries']['metric'],True);a.i(9,5,0,24)
    a.branch(5,2,0,'add_width');a.i(35,8,29,0)
    a.i(9,2,0,12)
    a.branch(4,8,0,'add_width');a.emit(0);a.i(9,2,0,24)
    a.label('add_width');a.r(0x21,18,18,2);a.i(35,2,29,0)
    a.i(55,31,29,16);a.r(8,0,31);a.i(9,29,29,32)
    a.label('dynamic_width');a.jump(engine['entries']['measure_common']);a.i(9,5,0,24)
    a.label('choice_clone');clone=a.pc;delta=clone-0x193520
    for va in range(0x193520,0x1936d0,4):
        word=struct.unpack_from('<I',original,va-DELTA)[0];op=word>>26
        if op in (2,3):
            target=(word&0x3ffffff)<<2
            if 0x193520<=target<0x1936d0:word=op<<26|((target+delta)>>2)
        a.emit(word)
    # Calls/slots in the cloned parser keep its stock command expansion and
    # row count. Only its units change from bytes/2 to measured pixels/24.
    a.blocks[0x193618+delta]=3<<26|a.labels['char_width']>>2
    for va in (0x193628,0x193638):a.blocks[va+delta]=0
    a.blocks[0x193698+delta]=3<<26|a.labels['dynamic_width']>>2
    # Use a separate epilogue to avoid overwriting any dynamic command path.
    a.label('width_result');a.i(9,8,0,24);a.i(9,2,17,23)
    a.r(0x1b,0,2,8);a.r(0x12,2,0)
    a.i(43,2,22,0);a.i(43,16,22,4)
    a.jump(0x1936a8+delta);a.emit(0)
    a.blocks[0x193660+delta]=2<<26|a.labels['width_result']>>2
    a.blocks[0x193664+delta]=0
    a.resolve()
    data.extend(b''.join(struct.pack('<I',a.blocks.get(va,0)) for va in range(start,a.pc,4)))
    return bytes(data),dict(entries=a.labels,name_mapping=[dict(jp=s,ru=t) for s,t in pairs],name_table=table,code_start=start,code_end=a.pc,text_end=text_end)


def patch_calls(data,original,info,engine):
    out=bytearray(data)
    for va in (0x1950a0,0x19512c):
        assert struct.unpack_from('<I',original,va-DELTA)[0]==3<<26|0x2e4e30>>2
        assert out[va-DELTA:va-DELTA+4]==original[va-DELTA:va-DELTA+4]
        struct.pack_into('<I',out,va-DELTA,3<<26|info['entries']['name_copy']>>2)
    va=0x1d3244
    assert struct.unpack_from('<I',out,va-DELTA)[0]==3<<26|engine['choice_measure']['entries']['choice_measure']>>2
    struct.pack_into('<I',out,va-DELTA,3<<26|info['entries']['choice_entry']>>2)
    return bytes(out)
