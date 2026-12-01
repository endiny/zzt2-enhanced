"""Guarded on-screen positioning of all day/location transition sprites."""
import struct
from functools import lru_cache

import en_catalog as catalog

MODE='screen_safe_v1'


@lru_cache(maxsize=1)
def specification():
    spec=catalog.read(catalog.ROOT/'translation/layout/transition_sprites.json')
    if spec['strategy']!=MODE:raise ValueError('Unknown transition sprite strategy')
    return spec


def files():
    return {row['file'] for row in specification()['sprites']}


def apply(data,file):
    spec=specification();result=bytearray(data);patches=[]
    for row in spec['sprites']:
        if row['file']!=file:continue
        start=row['record_offset'];old=bytes.fromhex(row['original_hex'])
        if result[start:start+32]!=old:
            raise ValueError('Transition sprite source record differs: '+file)
        x=row['x']
        if row['kind']=='location':
            x=min(x,spec['location_right_limit']-row['width'])
        if x<0 or x+row['width']>spec['screen_width'] or not 0<=row['y']<=spec['screen_height']-row['height']:
            raise ValueError('Transition sprite leaves the screen')
        if x==row['x']:continue
        offset=start+6;replacement=struct.pack('<h',x)
        result[offset:offset+2]=replacement
        patches.append(dict(id=f'transition_sprite_{row["texture"]}_{start:x}',offset=offset,
            capacity=2,old_hex=old[6:8].hex(),new_hex=replacement.hex(),
            unit=row['unit'],old_x=row['x'],new_x=x,old_right=row['screen_right'],
            new_right=x+row['width']))
    return bytes(result),patches
