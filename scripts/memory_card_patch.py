"""Default native save/load Yes/No descriptors to the affirmative entry."""
import struct

MODE = 'yes_default_v1'
TABLE = 0x28a0
STRIDE = 0x2c
YES_NO_IDS = tuple(range(10, 16)) + tuple(range(31, 39)) + tuple(range(42, 46))


def apply(data):
    if len(data) != 0x6e00 or struct.unpack_from('<I', data, 8)[0] != 0x735f80:
        raise ValueError('Unexpected MCMENU overlay profile')
    result = bytearray(data)
    patches = []
    found = []
    for index in range(46):
        start = TABLE + index * STRIDE
        ident = data[start]
        options = data[start+0x28:start+0x2b]
        if options != bytes([35, 36, 255]):
            continue
        offset = start + 0x24
        if struct.unpack_from('<i', data, offset)[0] != 1:
            raise ValueError('Unexpected Yes/No default')
        found.append(ident)
        result[offset:offset+4] = bytes(4)
        patches.append(dict(id=f'memory_card_default_yes_{ident}', offset=offset,
                            capacity=4, old_hex='01000000', new_hex='00000000'))
    if tuple(found) != YES_NO_IDS or data[TABLE+46*STRIDE] != 255:
        raise ValueError('Unexpected confirmation descriptor set')
    return bytes(result), patches
