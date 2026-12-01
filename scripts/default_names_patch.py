"""Temporary EN defaults-only mode; retain the original nine-byte save slots."""
import struct
from imenu_spacing_patch import Assembler, DELTA

MODE = 'defaults_only_v1'
TITLE_BASE = 0x743b80
COPY_CALLS = (0x1ecad0, 0x1ecadc, 0x1ecae8,
              0x1ecbe8, 0x1ecbf4, 0x1ecc00)


def helper_code(address, original, translated):
    """Return executable helpers plus immutable original JP names/prefix data.

    Runtime records point at complete translated strings. Only legacy state
    slots use original JP spellings, so no extended save format is needed.
    """
    a = Assembler(); a.at(address)
    old_rows = [struct.unpack_from('<3I', original, 0x306f28+i*20) for i in range(6)]
    mapping = {}
    prefix = bytearray(0xa2)
    for ident, row in enumerate(old_rows):
        for field, ptr in enumerate(row):
            off = ptr-DELTA
            raw = original[off:original.index(0, off)]
            if len(raw)>8:
                raise ValueError('Original playable name exceeds legacy slot')
            start = field*0x36+ident*9
            prefix[start:start+len(raw)] = raw
            new = struct.unpack_from('<I', translated, 0x306f28+ident*20+field*4)[0]
            if new in mapping and mapping[new]!=ptr:
                raise ValueError('Ambiguous canonical name mapping')
            mapping[new] = ptr

    # Leaf strcpy replacement, only at the six initializer call sites.
    # Match translated source pointers to original JP sources. Unknown
    # sources still use a bounded copy; every result is NUL-terminated.
    a.label('canonical_copy')
    a.address(8, 'mapping'); a.i(9,9,0,len(mapping))
    a.label('find')
    a.i(35,10,8,0); a.branch(4,10,5,'found'); a.emit(0)
    a.i(9,8,8,8); a.i(9,9,9,-1)
    a.branch(5,9,0,'find'); a.emit(0)
    a.branch(4,0,0,'copy'); a.emit(0)
    a.label('found'); a.i(35,5,8,4)
    a.label('copy')
    a.move(2,4); a.move(8,4); a.i(9,9,0,8)
    a.label('byte')
    a.i(36,10,5,0); a.i(40,10,8,0)
    a.branch(4,10,0,'copy_done'); a.i(9,8,8,1)
    a.i(9,5,5,1); a.i(9,9,9,-1)
    a.branch(5,9,0,'byte'); a.emit(0)
    a.i(40,0,8,0)
    a.label('copy_done'); a.r(8,0,31); a.emit(0)

    # Called after the runtime-record loop. Preserve its completed records'
    # IDs/flags and replace only the three name pointers for six playable IDs.
    a.label('runtime_defaults')
    a.address(8,0x405ea4); a.address(9,0x637dd0); a.i(9,10,0,6)
    a.label('record')
    for off in (4,8,12):
        a.i(35,11,8,off); a.i(43,11,9,off)
    a.i(9,8,8,20); a.i(9,9,9,20); a.i(9,10,10,-1)
    a.branch(5,10,0,'record'); a.emit(0)
    # Replay the two instructions replaced at 0x1ece98.
    a.i(15,3,0,0x40); a.i(35,4,3,0x5e90)
    a.r(8,0,31); a.emit(0)

    # Scenario default-name predicates: IDs outside the editable six retain
    # their native path. For the six, effective names are always defaults.
    for entry in (0x1eb140,0x1eb240):
        a.label(f'predicate_{entry:x}')
        a.r(0,8,0,4,16); a.r(3,8,0,8,16)
        a.i(11,9,8,6); a.branch(4,9,0,f'native_{entry:x}'); a.emit(0)
        a.r(8,0,31); a.i(9,2,0,1)
        a.label(f'native_{entry:x}')
        a.emit(0x27bdffb0); a.emit(0x3c060040)
        a.jump(entry+8); a.emit(0)

    # TITLE's PLAYER row must not round-trip through its eight-byte fields.
    a.label('title_name')
    a.i(11,8,4,2); a.branch(4,8,0,'title_native'); a.emit(0)
    a.address(8,0x7558a0); a.i(35,9,8,0)
    a.i(11,10,9,6); a.branch(4,10,0,'title_native'); a.emit(0)
    a.r(0,10,0,9,2); a.r(0x21,9,9,10); a.r(0,9,0,9,2)
    a.address(8,0x405ea4); a.r(0x21,8,8,9)
    a.r(0,9,0,4,2); a.r(0x21,8,8,9)
    a.i(35,2,8,8); a.r(8,0,31); a.emit(0)
    a.label('title_native')
    a.emit(0x00041080); a.emit(0x00441821)
    a.jump(0x74d6d8); a.emit(0)

    # Each CHARACTER row may describe a different ID during a cross-fade.
    # Preserve the row's input ID, independently of the last confirmed editor.
    a.label('title_row_begin')
    a.i(9,29,29,-0x80); a.i(63,31,29,0x50)
    a.i(43,4,29,0x5c); a.jump(0x74de68); a.emit(0)
    a.label('title_row_name')
    a.i(35,9,29,0x5c)
    a.i(11,10,9,6); a.branch(4,10,0,'title_native'); a.emit(0)
    a.r(0,10,0,9,2); a.r(0x21,9,9,10); a.r(0,9,0,9,2)
    a.address(8,0x405ea4); a.r(0x21,8,8,9)
    a.r(0,9,0,4,2); a.r(0x21,8,8,9)
    a.i(35,2,8,8); a.r(8,0,31); a.emit(0)

    # Saved epilogue headers keep9-byte JP fields. Translate only sprintf's
    # surname argument; preserve the state format and every date argument.
    a.label('epilogue_slot_name')
    a.address(12,'slot_names'); a.i(9,13,0,6)
    a.label('slot_find')
    a.i(35,14,12,0); a.i(35,15,6,0)
    a.branch(5,14,15,'slot_next'); a.emit(0)
    a.i(35,14,12,4); a.i(35,15,6,4)
    a.branch(5,14,15,'slot_next'); a.emit(0)
    a.i(35,6,12,8); a.branch(4,0,0,'slot_print'); a.emit(0)
    a.label('slot_next'); a.i(9,12,12,12); a.i(9,13,13,-1)
    a.branch(5,13,0,'slot_find'); a.emit(0)
    a.label('slot_print'); a.jump(0x2e47b0); a.emit(0)
    a.label('slot_names')
    for ident in range(6):
        ptr=old_rows[ident][0]; off=ptr-DELTA
        raw=original[off:original.index(0,off)][:8].ljust(8,b'\0')
        a.emit(struct.unpack_from('<I',raw,0)[0]);a.emit(struct.unpack_from('<I',raw,4)[0])
        a.emit(struct.unpack_from('<I',translated,0x306f28+ident*20)[0])

    a.label('title_profile_fit')
    a.i(9,29,29,-0x30)
    for reg,off in ((16,0),(17,8),(18,16),(31,32)):a.i(63,reg,29,off)
    a.move(16,4);a.jump(0x2e4f48,True);a.emit(0);a.move(17,2)
    a.i(9,8,17,1);a.i(9,9,0,512);a.r(0x1b,0,9,8);a.r(0x12,18,0)
    a.i(10,8,18,17);a.branch(5,8,0,'profile_even');a.emit(0);a.i(9,18,0,16)
    a.label('profile_even');a.i(12,18,18,0xfffe)
    a.move(4,18);a.jump(0x32f2e0,True);a.i(9,5,0,16)
    a.move(4,18);a.jump(0x32f2a0,True);a.i(9,5,0,16)
    a.r(2,8,0,18,1);a.i(9,9,17,1);a.r(0x18,8,8,9)
    a.i(9,9,0,256);a.r(0x23,4,9,8);a.r(2,4,0,4,1)
    a.jump(0x32f620,True);a.move(5,0)
    a.jump(0x32f100,True);a.move(4,16)
    a.i(9,4,0,16);a.jump(0x32f2e0,True);a.i(9,5,0,16)
    a.i(9,4,0,16);a.jump(0x32f2a0,True);a.i(9,5,0,16)
    for reg,off in ((16,0),(17,8),(18,16),(31,32)):a.i(55,reg,29,off)
    a.r(8,0,31);a.i(9,29,29,0x30)

    a.label('mapping')
    for new,old in sorted(mapping.items()):
        a.emit(new); a.emit(old)
    a.label('prefix')
    padded = bytes(prefix)+b'\0'*((-len(prefix))%4)
    for off in range(0,len(padded),4): a.emit(struct.unpack_from('<I',padded,off)[0])
    a.resolve()
    return (b''.join(struct.pack('<I',a.blocks[pc]) for pc in range(address,a.pc,4)),
            {key:a.labels[key] for key in ('canonical_copy','runtime_defaults',
                                          'predicate_1eb140','predicate_1eb240','title_name',
                                          'title_row_begin','title_row_name','epilogue_slot_name','title_profile_fit','prefix')})


def replace(data, offset, old, new, name, patches):
    if len(old)!=len(new) or data[offset:offset+len(old)]!=old:
        raise ValueError(f'Default name patch guard failed: {name}')
    data[offset:offset+len(new)]=new
    patches.append(dict(id=name,kind='engine_patch',offset=offset,capacity=len(new),
                        old_hex=old.hex(),new_hex=new.hex()))


def words(*values):
    return struct.pack('<'+'I'*len(values),*values)


def apply_elf(data, labels):
    patched=bytearray(data); patches=[]
    replace(patched,0x34bf88-DELTA,words(0x0c0b91ec),
            words(0x0c000000|labels['epilogue_slot_name']>>2),'name_epilogue_slot',patches)
    for va in COPY_CALLS:
        replace(patched,va-DELTA,words(0x0c0b938c),
                words(0x0c000000|labels['canonical_copy']>>2),f'name_init_{va:x}',patches)
    replace(patched,0x1ece98-DELTA,words(0x3c030040,0x8c645e90),
            words(0x0c000000|labels['runtime_defaults']>>2,0),'name_runtime_defaults',patches)
    for va in (0x1eb140,0x1eb240):
        replace(patched,va-DELTA,words(0x27bdffb0,0x3c060040),
                words(0x08000000|labels[f'predicate_{va:x}']>>2,0),f'name_predicate_{va:x}',patches)
    return bytes(patched),patches


def apply_title(data, labels):
    if data[:4]!=b'MWo3' or struct.unpack_from('<I',data,8)[0]!=TITLE_BASE:
        raise ValueError('Unexpected JP TITLE overlay mapping')
    patched=bytearray(data); patches=[]
    # Character selection: use the native "keep current name" continuation
    # before scheduling the question (0x747210) or editor setup (0x747660).
    # All character selection/availability checks before these sites remain.
    replace(patched,0x74779c-TITLE_BASE,words(0x24847210),
            words(0x24846ad0),'name_skip_question_after_selection',patches)
    replace(patched,0x7477b8-TITLE_BASE,words(0x24847660),
            words(0x24846ad0),'name_skip_direct_editor_after_selection',patches)
    # Native outer flow already interprets return +1 as confirmed and
    # performs its usual transition. Do not run blank-field commit afterward.
    replace(patched,0x74d2b0-TITLE_BASE,words(0x27bdffb0,0x3c020075),
            words(0x03e00008,0x24020001),'name_editor_auto_confirm',patches)
    replace(patched,0x74d580-TITLE_BASE,words(0x27bdff50,0x0000282d),
            words(0x03e00008,0),'name_editor_skip_commit',patches)
    replace(patched,0x74d6d0-TITLE_BASE,words(0x00041080,0x00441821),
            words(0x08000000|labels['title_name']>>2,0),'name_player_row_defaults',patches)
    replace(patched,0x74de60-TITLE_BASE,words(0x27bdff80,0xffbf0050),
            words(0x08000000|labels['title_row_begin']>>2,0),'name_character_row_identity',patches)
    for va in (0x74df70,0x74dfa0):
        replace(patched,va-TITLE_BASE,words(0x0c1d35b4),
                words(0x0c000000|labels['title_row_name']>>2),f'name_character_label_{va:x}',patches)
    for start,end,reg in ((0x74eae4,0x74eb38,20),(0x74ec1c,0x74ec70,17)):
        a=Assembler();a.at(start);a.jump(labels['title_profile_fit'],True);a.i(35,4,reg,4)
        while a.pc<end:a.emit(0)
        a.resolve();new=b''.join(words(a.blocks[p]) for p in sorted(a.blocks))
        # Validate every original instruction by source-locked caller sequence.
        old=data[start-TITLE_BASE:end-TITLE_BASE]
        if struct.unpack_from('<I',old,8)[0]!=0x0c0b94fa or struct.unpack_from('<I',old,len(old)-8)[0]!=0x0c0cbc40:
            raise ValueError('Native CHARACTER profile print block differs')
        replace(patched,start-TITLE_BASE,old,new,f'name_profile_fit_{start:x}',patches)
    return bytes(patched),patches
