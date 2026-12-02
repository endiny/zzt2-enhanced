"""Review-only R1 caption mockups from native textures and FONT_IMENU.

Does not write TIM2, active recipes or ISO. Other diagram captions remain JP.
"""
from pathlib import Path
import en_catalog as catalog
from extract import archive_entries
from inspect_font import png
from prepare_epilogue_menus import prepare, unpack
from prepare_opening_title_probe import raster


def preview():
    root=catalog.ROOT
    _,_,rows=catalog.load()
    text=rows['graphics/button_configuration_review::BRACE'].msgstr
    if text!='Brace / Cling / Crawl':raise ValueError('Review caption changed; revise line split')
    files,_=prepare(spec_path='translation/graphics/frontend-menus.json')
    archive='OPTION/OPTION3.DAT';path=root/'extracted/jp/archives/ROOT'/archive
    entries={e['path']:e for e in archive_entries(path,path)}
    textures={}
    for name,e in entries.items():
        if name.endswith('.TM2'):
            textures[name]=unpack(files[archive][e['offset']:e['offset']+e['size']])
    folder=root/'extracted/jp/archives/ROOT/FONT'
    font,table=(folder/'FONT_IMENU.DAT').read_bytes(),(folder/'FONT_IMENU.TBL').read_bytes()
    out=root/'build/button_configuration_review';out.mkdir(exist_ok=True)
    canvases=[];placements=[]
    for name,size,lines in [('one_line',14,[text]),('two_lines',16,['Brace / Cling','Crawl'])]:
        canvas=[[(0,0,0)]*640 for _ in range(448)]
        def draw(member,box,dx,dy,omit_caption=False):
            _,grid,colors=textures['TEX/'+member+'.TM2'];sx,sy,ex,ey=box
            for y in range(ey-sy):
                for x in range(ex-sx):
                    if dy+y>=448 or dx+x>=640:continue
                    if omit_caption and 22<=sy+y<62:continue
                    red,green,blue,alpha=colors[grid[sy+y][sx+x]];a=min(alpha/128,1)
                    old=canvas[dy+y][dx+x]
                    canvas[dy+y][dx+x]=tuple(round(v*a+old[k]*(1-a)) for k,v in enumerate([red,green,blue]))
        draw('29023',(0,0,640,448),0,0)
        draw('29600',(0,0,640,60),0,0)
        draw('29804',(0,0,266,57),0,0)
        draw('29804',(0,63,266,93),362,21)
        draw('29078',(0,0,429,342),20,108)
        draw('29077',(0,140,83,158),339,60)
        draw('29077',(0,140,83,158),339,85)
        draw('29077',(0,140,83,158),434,110)
        draw('29077',(0,0,381,72),229,58)
        draw('29077',(0,80,93,98),229,60)
        draw('29079',(0,0,171,291),448,138,True)
        for n,line in enumerate(lines):
            ink=raster(line,size,font,table);width=len(ink[0])
            if width>163:raise ValueError('Caption leaves right panel')
            x0=448+169-width;y0=138+24+n*18
            for y,values in enumerate(ink):
                for x,a in enumerate(values):
                    old=canvas[y0+y][x0+x]
                    canvas[y0+y][x0+x]=tuple(round(255*a+v*(1-a)) for v in old)
            placements.append(dict(variant=name,text=line,size=size,x=x0,y=y0,width=width,height=size))
        canvases.append(canvas)
        rgb=bytes(v for row in canvas for yy in range(2) for pixel in row for xx in range(2) for v in pixel)
        png(out/('r1_'+name+'.png'),1280,896,rgb)
    # Side-by-side crops, native UI enlarged 3x. Left=14px one line; right=16px two lines.
    combined=[]
    for y in range(130,222):
        row=canvases[0][y][420:640]+[(80,90,100)]*4+canvases[1][y][420:640]
        for yy in range(3):
            for pixel in row:
                for xx in range(3):combined.extend(pixel)
    png(out/'r1_comparison.png',1332,276,bytes(combined))
    report=dict(status='review_mockup_not_game_capture',caption=text,placements=placements,
                other_captions='Original JP context; full EN layout not implemented',
                iso_modified=False,runtime_verified=False)
    catalog.dump(root/'translation/reviews/button_configuration_caption_preview.json',report)
    print(out/'r1_comparison.png')


if __name__=='__main__':preview()
