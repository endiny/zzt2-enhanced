"""Bound case12918 over all eight legal native constructor templates."""
import json
import struct
from pathlib import Path
from probe_choice_12918 import ROOT,HERE,digest,metric_table

def main():
    previous=json.loads((HERE/'choice_12918_profile_evidence.json').read_text(encoding='utf-8'))
    allmenus=json.loads((HERE/'all_choice_groups_screening.json').read_text(encoding='utf-8'))
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();delta=0xfef80
    definitions=[]
    for style in range(8):
        config,menu=struct.unpack_from('<II',elf,0x3e13e0-delta+8*style)
        if style<6:
            name='extracted/jp/disc/SLPS_256.06';data=elf;base=delta
        else:
            name='extracted/jp/archives/ROOT/OVERLAY/DISC/'+('GAMERESULT' if style==6 else 'CMPSMENU')+'.BIN'
            data=(ROOT/name).read_bytes();base=struct.unpack_from('<I',data,8)[0]
        words=struct.unpack_from('<17i',data,config-base+0x44)
        template=struct.unpack_from('<12i',data,menu-base)
        enabled,cols,rows,qx,qy,sx,sy,*_=words
        assert enabled==1 and cols==25 and rows==30 and qx==sx and qx in (20,22,24)
        assert words[11]==2 and template[8]==0
        definitions.append(dict(style=style,source=name,source_sha256=digest(data),source_load_base=base,
            config_VA=config,template_VA=menu,textconfig_signed_words=list(words),template_words=list(template),
            config_guard_hex=data[config-base:config-base+0x100].hex(),
            template_guard_hex=data[menu-base:menu-base+0x30].hex(),
            grid_byte_columns=2*cols,grid_rows=rows,quad=[qx,qy],step=[sx,sy],font_window_id=words[11],row_gap=template[8]))
    metrics=metric_table()
    def metric(c):
        at=ord(c)-32
        return 12+((metrics[at//2]>>(4*(at&1)))&15)
    cases=[]
    for menu in allmenus['menus']:
        style_cases=[]
        for definition in definitions:
            qx,qy=definition['quad'];sx,sy=definition['step']
            width=max(o['native_measure'] for o in menu['options'])*sx
            options=[]
            for o in menu['options']:
                text=o['en_from_current_PO'];n=len(text)
                advances=[max(sx//2,(metric(c)*qx+23)//24) for c in text]
                native=(n-1)*(sx//2)+qx;scaled=sum(advances[:-1])+qx
                options.append(dict(po_id=o['po_id'],native_last_quad=native,scaled_last_quad=scaled,
                    scaled_advances=advances,pass_both=native<=width and scaled<=width))
            end=max(max(o['native_last_quad'],o['scaled_last_quad']) for o in options)
            style_cases.append(dict(style=definition['style'],viewport_width=width,max_quad_end=end,
                full_quad_margin=width-end,option_rows=len(options),source_rows_same=True,
                options=options,passes=all(o['pass_both'] for o in options)))
        cases.append(dict(call_offset=menu['call_offset'],style_cases=style_cases,
            all_8_styles_pass=all(s['passes'] for s in style_cases),
            option_keys=[o['po_id'] for o in menu['options']]))
    failed={m['call_offset'] for m in cases if not m['all_8_styles_pass']}
    consumers={}
    for menu in cases:
        for key in menu['option_keys']:consumers.setdefault(key,[]).append(menu['call_offset'])
    for menu in cases:
        menu['shared_failed_calls']=sorted({call for key in menu['option_keys'] for call in consumers[key] if call in failed})
        menu['candidate_after_closure']=menu['all_8_styles_pass'] and not menu['shared_failed_calls']
    selected=next(m for m in cases if m['call_offset']==0x12918)
    assert selected['candidate_after_closure'] and len(selected['option_keys'])==2
    assert [(s['viewport_width'],s['max_quad_end']) for s in selected['style_cases']][-2:]==[(396,395),(360,360)]
    result=dict(scope='Native constructor styles0..7, options-only case12918; prompt separate hold',
        definitions=definitions,all_direct_S01_menus=cases,selected_case=selected,
        prior_case_sha256=digest((HERE/'choice_12918_profile_evidence.json').read_bytes()),
        prior_allmenus_sha256=digest((HERE/'all_choice_groups_screening.json').read_bytes()),
        metric_table_hex=metrics.hex(),
        scaled_formula='advance=max(floor(stepX/2),ceil(metric*quadX/24)); quad right=sum(advances[:-1])+quadX',
        status='all_legal_styles_geometry_proven_candidate_pending_independent_review',runtime_verified=False,
        exact_style_at_case='unresolved but unnecessary for this options-only universal bound',
        profile_proposal=dict(id='s01_choice_all_native_styles_plain_12918_candidate',
            consumer_VA=0x1d3190,ordered_keys=selected['option_keys'],layout_policy='preserve_current_PO_no_reflow',
            legal_styles=list(range(8)),rows_per_option=1,full_menu_rows=2,grid_byte_columns=50,grid_rows=30,
            minimum_full_quad_margin_pixels=0,commands_allowed=False,prompt_included=False),
        limits=['All legal constructor templates are guarded, not every possible corrupt/stale runtime object.',
            'Native CP932 mode0 and constructor halfwidth flags0/1 as in prior exact code guards.',
            'No claim actual style is0; width bound holds independently over every legal style.',
            'Style7 has exactly0 full-quad right margin: boundary is not overshoot; game visual QA pending.',
            'Prompt494 mode6/timing/page behavior remains hold; no ISO or targets changed.'])
    (HERE/'all_native_styles_evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(styles=len(definitions),menus=len(cases),all_styles_pass=sum(c['all_8_styles_pass'] for c in cases),
        closure_candidates=[hex(c['call_offset']) for c in cases if c['candidate_after_closure']],status=result['status'])))

if __name__=='__main__':main()
