"""Guarded OPTION texture descriptors for normal-width translated labels."""
import struct
import en_catalog as catalog


def apply(data):
    spec=catalog.read(catalog.ROOT/'translation/layout/frontend_sprites.json')
    original=(catalog.ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/OPTION.BIN').read_bytes()
    if catalog.sha(original)!=spec['source_sha256']:
        raise ValueError('OPTION descriptor source differs')
    result=bytearray(data);patches=[]
    for row in spec['records']:
        offset=row['offset'];old=bytes.fromhex(row['old_hex']);new=bytes.fromhex(row['new_hex'])
        if len(old)!=16 or len(new)!=16 or result[offset:offset+16]!=old:
            raise ValueError('OPTION descriptor guard differs')
        texture,width,height,unused,u,v,end_u,end_v=struct.unpack('<8H',new)
        atlas_width,atlas_height=(504,272) if texture==29801 else (272,96)
        if width!=end_u-u or height!=end_v-v or end_u>atlas_width or end_v>atlas_height:
            raise ValueError('OPTION descriptor leaves atlas or distorts glyphs')
        result[offset:offset+16]=new
        patches.append(dict(id=f'frontend_sprite_{offset:x}',offset=offset,capacity=16,
                            old_hex=old.hex(),new_hex=new.hex()))
    return bytes(result),patches
