"""Add a resident English text bank after the original EE BSS.

Reuse the original empty final PT_LOAD; move the three verified heap starts.
Original BSS zeroing ends before the bank and stays unchanged.
"""
import struct
from en_text_codec import encode_text

DELTA = 0xfef80
BANK_VA = 0x865e80
PH_INDEX = 128


def align(value, size=128):
    return (value + size - 1) // size * size


def build_bank(entries):
    # Native text consumers accept byte pointers (the original pools already
    # contain unaligned strings). Keep NUL-terminated bytes intact, but avoid
    # per-string padding and reuse suffixes at CP932 character boundaries.
    # Longest-first ordering makes packing independent of recipe entry order.
    strings = set()
    for entry in entries:
        raw = encode_text(entry['target_en'])
        if b'\0' in raw or any(c < 32 and c != 10 for c in raw):
            raise ValueError('Unsupported text bank bytes')
        strings.add(raw)
    data, addresses, boundaries = bytearray(), {}, set()
    for raw in sorted(strings, key=lambda value: (-len(value), value)):
        target = raw + b'\0'
        offset = data.find(target)
        while offset >= 0 and offset not in boundaries:
            offset = data.find(target, offset + 1)
        if offset < 0:
            offset = len(data)
            pos = 0
            while pos < len(raw):
                boundaries.add(offset + pos)
                pos += 2 if raw[pos] >= 0x80 else 1
            boundaries.add(offset + len(raw))
            data.extend(target)
        addresses[raw] = BANK_VA + offset
    return bytes(data), addresses


def extend_elf(original, bank, executable=False):
    if original[:7] != b'\x7fELF\x01\x01\x01':
        raise ValueError('Expected original ELF32')
    phoff = struct.unpack_from('<I', original, 28)[0]
    stride, count = struct.unpack_from('<HH', original, 42)
    if stride != 32 or count != 129:
        raise ValueError('Unexpected original program headers')
    ph = phoff + PH_INDEX * stride
    expected = (1, 0x38ef00, BANK_VA, BANK_VA, 0, 0, 6, 16)
    if struct.unpack_from('<8I', original, ph) != expected:
        raise ValueError('Final empty PT_LOAD differs')
    if max(struct.unpack_from('<I', original, phoff + i*stride+8)[0] + struct.unpack_from('<I', original, phoff + i*stride+20)[0] for i in range(count)) != BANK_VA:
        raise ValueError('Bank would overlap original load segments')
    start = align(len(original))
    heap = align(BANK_VA + len(bank))
    if not bank or heap >= 0x1000000:
        raise ValueError('Unsupported bank size/heap budget')
    modified, patches = bytearray(original), []

    def replace(offset, before, after, name):
        if original[offset:offset+len(before)] != before or len(before) != len(after):
            raise ValueError(f'Original guard failed: {name}')
        modified[offset:offset+len(after)] = after
        patches.append(dict(offset=offset, size=len(after), id=name, old_hex=before.hex(), new_hex=after.hex()))

    replace(ph, struct.pack('<8I', *expected), struct.pack('<8I', 1, start, BANK_VA, BANK_VA, len(bank), heap-BANK_VA, 5 if executable else 4, 128), 'resident_english_PT_LOAD')
    low = heap & 65535
    high = (heap - (low if low < 32768 else low-65536)) >> 16
    for va, before, after, name in [
        (0x1001d0, 0x3c040086, 0x3c040000 | high, 'SetupHeap_high'),
        (0x1001d8, 0x24845e80, 0x24840000 | low, 'SetupHeap_low'),
        (0x2d031c, 0x3c020086, 0x3c020000 | high, 'custom_heap_budget_high'),
        (0x2d0320, 0x24425e80, 0x24420000 | low, 'custom_heap_budget_low'),
    ]:
        replace(va-DELTA, struct.pack('<I', before), struct.pack('<I', after), name)
    replace(0x33b3b4, struct.pack('<I', BANK_VA), struct.pack('<I', heap), 'libkernel_break_start')
    # This separate constant belongs to the BSS clear, not the heap. English
    # data loaded by the last segment must never be zeroed by startup.
    if original[0x100120-DELTA:0x10012c-DELTA] != bytes.fromhex('8600033c80de4224805e6324'):
        raise ValueError('Original BSS-clear guard differs')
    modified.extend(b'\0' * (start-len(modified)))
    modified.extend(bank)
    if (BANK_VA - start) % 128 or heap <= BANK_VA:
        raise ValueError('Invalid bank segment mapping')
    return bytes(modified), dict(bank_va=BANK_VA, bank_file_offset=start, bank_bytes=len(bank),
                                 heap_start=heap, original_heap_start=BANK_VA,
                                 heap_reserved_bytes=heap-BANK_VA, patches=patches)
