"""PO-backed menu rasters; retain JP TIM2 headers, control icons and CLUT."""
import struct
from pathlib import Path
import en_catalog as catalog
from extract import archive_entries
from catalog_graphic_text import decode
from prepare_opening_title_probe import raster
from inspect_font import png

ROOT = catalog.ROOT
MODE = 'native_ui_v1'


def apply_format(data):
    index, _, rows = catalog.load()
    key='graphics/epilogue_menus::SLOT_FORMAT'
    unit, row=index['units'][key],rows[key]
    offset=unit['format_binding']['offset']
    old=row.msgid.encode('cp932')+b'\0';new=row.msgstr.encode('ascii')+b'\0'
    if len(old)!=len(new) or data[offset:offset+len(old)]!=old:
        raise ValueError('Epilogue slot format source/capacity differs')
    return data[:offset]+new+data[offset+len(old):], [dict(id='epilogue_slot_format',offset=offset,capacity=len(old),old_hex=old.hex(),new_hex=new.hex())]


def unpack(data):
    info, _ = decode(data)
    if info['palette_type'] != 3 or info['image_offset'] != 64:
        raise ValueError('Unsupported menu texture')
    w, h, kind = info['width'], info['height'], info['image_type']
    grid = [[(data[64+(y*w+x)//2] >> (4*((y*w+x)%2))) & 15
             if kind == 4 else data[64+y*w+x] for x in range(w)] for y in range(h)]
    colors = list(struct.iter_unpack('<4B', data[info['palette_offset']:info['palette_offset']+info['palette_bytes']]))
    if kind == 5:
        colors = [colors[(i & ~24) | ((i & 8)<<1) | ((i & 16)>>1)] for i in range(256)]
    return info, grid, colors


def prepare(previews=None, spec_path='translation/graphics/epilogue-menus.json'):
    spec = catalog.read(ROOT/spec_path)
    index, _, rows = catalog.load()
    lock = {r['path']: r for r in catalog.read(ROOT/'manifests/jp.json')['archives']['ROOT']}
    fontpath = ROOT/'extracted/jp/archives/ROOT/FONT'
    font, table = (fontpath/'FONTALL.DAT').read_bytes(), (fontpath/'FONTALL.TBL').read_bytes()
    for n, data in [('FONTALL.DAT',font),('FONTALL.TBL',table)]:
        if catalog.sha(data) != lock['FONT/'+n]['sha256']:raise ValueError('Font differs')
    menu_font, menu_table = (fontpath/'FONT_IMENU.DAT').read_bytes(), (fontpath/'FONT_IMENU.TBL').read_bytes()
    for n, data in [('FONT_IMENU.DAT',menu_font),('FONT_IMENU.TBL',menu_table)]:
        if catalog.sha(data) != lock['FONT/'+n]['sha256']:raise ValueError('Menu font differs')
    candidates, reports, placements = {}, [], []
    for archive, selections in spec['archives'].items():
        path = ROOT/'extracted/jp/archives/ROOT'/archive
        source = path.read_bytes()
        if catalog.sha(source) != lock[archive]['sha256']:raise ValueError('Menu archive differs')
        entries = {r['path']: r for r in archive_entries(path,path)}
        donorpath = ROOT/'extracted/undub/archives/ROOT'/archive
        donor = donorpath.read_bytes()
        donorlock = next(r for r in catalog.read(ROOT/'manifests/undub.json')['archives']['ROOT'] if r['path']==archive)
        if catalog.sha(donor) != donorlock['sha256']:raise ValueError('Donor differs')
        donors = {r['path']:r for r in archive_entries(donorpath,donorpath)}
        result, payloads = bytearray(source), []
        for selected in selections:
            member = selected['member']; e, d = entries[member], donors[member]
            old = source[e['offset']:e['offset']+e['size']]
            us = donor[d['offset']:d['offset']+d['size']]
            info, native, colors = unpack(old)
            _, donorgrid, donorcolors = unpack(us)
            w,h = info['width'],info['height']
            def nearest(color):
                if selected.get('alpha_aware'):
                    def distance(other):
                        return sum(((other[k]*other[3]-color[k]*color[3])/128)**2 for k in range(3))+(other[3]-color[3])**2
                    return min(range(len(colors)), key=lambda i:distance(colors[i]))
                return min(range(len(colors)), key=lambda i:sum((colors[i][k]-color[k])**2 for k in range(4)))
            mapping = [nearest(c) for c in donorcolors]
            grid = [row[:] for row in native]
            for clear in selected.get('clear_rects', []):
                x0,y0,x1,y1 = clear['box']
                samples = native[clear['sample_y']]
                for y in range(y0,y1):grid[y][x0:x1]=samples[x0:x1]
            for rect in selected.get('donor_rects',[]):
                x0,y0,x1,y1 = rect
                for y in range(y0,y1):
                    for x in range(x0,x1):grid[y][x]=mapping[donorgrid[y][x]]
            for transfer in selected.get('native_icons',[]):
                sx,sy,dx,dy,iw,ih = transfer
                for y in range(ih):
                    for x in range(iw):grid[dy+y][dx+x]=native[sy+y][sx+x]
            # Repeated native bevels provide an intact background at each pixel.
            # Pick the brightest sample across JP and US rows: all lettering is
            # dark, and the different labels leave complementary clean samples.
            if 'label_background' in selected:
                bg=selected['label_background'];x0,x1=bg['x'];starts=bg['rows'];height=bg['height']
                clean=[[max([native[y+dy][x] for y in starts]+[mapping[donorgrid[y+dy][x]] for y in starts],
                    key=lambda v:sum(colors[v][:3])) for x in range(x0,x1)] for dy in range(height)]
                for start in starts:
                    for dy in range(height):grid[start+dy][x0:x1]=clean[dy][:]
            for line in selected.get('lines',[]):
                unit, row = index['units'][line['unit']], rows[line['unit']]
                catalog.validate_graphic_binding(unit)
                if 'fuzzy' in row.flags:raise ValueError('Unreviewed graphic')
                x0,y0,x1,y1 = line['box']
                if 'native_glyphs' in line:
                    glyphs=line['native_glyphs'];gap=line.get('glyph_gap',1)
                    if any(ch not in glyphs for ch in row.msgstr):
                        raise ValueError('Missing native menu glyph')
                    width=sum(glyphs[ch][2]-glyphs[ch][0] for ch in row.msgstr)+gap*(len(row.msgstr)-1)
                    height=max(glyphs[ch][3]-glyphs[ch][1] for ch in row.msgstr)
                    if width>x1-x0 or height>y1-y0:raise ValueError('Menu label exceeds native box: '+line['unit'])
                    for y in range(y0,y1):
                        grid[y][x0:x1]=[native[y][line['clear_sample_x']]]*(x1-x0)
                    x=x0;y=y0+(y1-y0-height)//2
                    for ch in row.msgstr:
                        sx,sy,ex,ey=glyphs[ch]
                        for iy in range(ey-sy):grid[y+iy][x:x+ex-sx]=native[sy+iy][sx:ex]
                        x+=ex-sx+gap
                    placements.append(dict(unit=line['unit'],text=row.msgstr,box=line['box'],member=member,
                                           x=x0,y=y,width=width,height=height,native_glyphs=True))
                    continue
                if 'donor_text' in line:
                    if row.msgstr != line['donor_text']:
                        raise ValueError('Donor label differs from PO: '+line['unit'])
                    for y in range(y0,y1):
                        for x in range(x0,x1):grid[y][x]=mapping[donorgrid[y][x]]
                    placements.append(dict(unit=line['unit'],text=row.msgstr,box=line['box'],member=member,donor=True))
                    continue
                if 'clear_sample_x' in line:
                    for y in range(y0,y1):
                        samples = native if selected.get('alpha_aware') else grid
                        value = samples[y][line['clear_sample_x']]
                        for x in range(x0,x1):grid[y][x]=value
                elif 'clear_sample_y' in line:
                    samples=grid[line['clear_sample_y']][:]
                    for y in range(y0,y1):grid[y][x0:x1]=samples[x0:x1]
                if line.get('font') not in (None, 'FONT_IMENU'):
                    raise ValueError('Unsupported menu font')
                ink = (raster(row.msgstr,line['size'],menu_font,menu_table) if line.get('font')=='FONT_IMENU'
                       else raster(row.msgstr,line['size'],font,table))
                if line.get('center_visible_ink'):
                    points=[(x,y) for y,values in enumerate(ink) for x,a in enumerate(values) if a>0]
                    left=min(x for x,y in points);right=max(x for x,y in points)+1
                    top=min(y for x,y in points);bottom=max(y for x,y in points)+1
                    ink=[values[left:right] for values in ink[top:bottom]]
                iw,ih = len(ink[0]),len(ink)
                x = x0 if line.get('align')=='left' else (x0+x1-iw)//2
                y = y0+(y1-y0-ih)//2
                if x<x0 or x+iw>x1 or y<y0 or y+ih>y1:raise ValueError('Menu label exceeds native box: '+line['unit'])
                rgb = tuple(line.get('color',[255,255,255]))
                for iy, values in enumerate(ink):
                    for ix,a in enumerate(values):
                        if a<=0:continue
                        before=colors[grid[y+iy][x+ix]]
                        if selected.get('alpha_aware'):
                            background_alpha=before[3]/128
                            alpha=a+background_alpha*(1-a)
                            color=tuple(round((rgb[k]*a+before[k]*background_alpha*(1-a))/alpha)
                                        for k in range(3))+(round(128*alpha),)
                        else:
                            color=tuple(round(before[k]*(1-a)+rgb[k]*a) for k in range(3))+(max(before[3],round(128*a)),)
                        grid[y+iy][x+ix]=nearest(color)
                placements.append(dict(unit=line['unit'],text=row.msgstr,box=line['box'],x=x,y=y,width=iw,height=ih,member=member))
            pixels = (bytes(grid[y][x] | grid[y][x+1]<<4 for y in range(h) for x in range(0,w,2))
                      if info['image_type']==4 else bytes(v for row in grid for v in row))
            new=old[:64]+pixels+old[64+info['image_bytes']:]
            if len(new)!=len(old) or new[:64]!=old[:64] or new[info['palette_offset']:]!=old[info['palette_offset']:]:raise ValueError('Menu header/CLUT changed')
            at=e['offset'];result[at:at+e['size']]=new
            payloads.append(dict(member=member,offset=at,start=64,end=64+len(pixels),replacement_payload_sha256=catalog.sha(pixels)))
            if previews:
                folder=Path(previews);folder.mkdir(parents=True,exist_ok=True)
                _,rgb=decode(new);png(folder/(Path(archive).stem+'_'+Path(member).stem+'.png'),w,h,rgb)
        allowed=set()
        for p in payloads:allowed.update(range(p['offset']+p['start'],p['offset']+p['end']))
        if len(result)!=len(source) or any(i not in allowed for i,(a,b) in enumerate(zip(source,result)) if a!=b):raise ValueError('Menu change outside pixel payloads')
        candidates[archive]=bytes(result)
        reports.append(dict(file=archive,approved_payloads=payloads,original_sha256=catalog.sha(source),candidate_sha256=catalog.sha(result)))
    return candidates,dict(archives=reports,placements=placements,runtime_verified=False)


if __name__=='__main__':
    _, report=prepare(ROOT/'build/epilogue_menu/previews')
    catalog.dump(ROOT/'translation/reviews/epilogue_menus_candidate.json',report)
    print(dict(archives=len(report['archives']),labels=len(report['placements'])))
