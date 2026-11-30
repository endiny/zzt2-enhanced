"""Bounded current-PO choice geometry, with exact original instruction guards."""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE=Path(__file__).parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from imenu_spacing_patch import metric_table

def digest(data):return hashlib.sha256(data).hexdigest()
def main():
    evidence_path=HERE/'source_consumer_evidence.json'
    evidence=json.loads(evidence_path.read_text(encoding='utf-8'))
    for catalog,sha in evidence['po_catalog_sha256'].items():
        assert digest((ROOT/'translation/catalogs/en'/catalog).read_bytes())==sha
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    overlay=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/M1_02_00.BIN').read_bytes()
    assert digest(elf)==evidence['ELF_sha256']
    assert digest(overlay)==evidence['source_sha256']
    base=evidence['load_base'];delta=0xfef80
    menu=next(m for m in evidence['choice_evidence']['resolved'] if m['call_offset']==0x12918)
    by_record={r['record_offset']:r for r in evidence['records']}
    table=metric_table()
    def metric(c):
        at=ord(c)-32
        return 12+((table[at//2]>>(4*(at&1)))&15)
    options=[]
    for option in menu['options']:
        record=by_record[option['record_offset']]
        text=record['target_en_from_current_PO']
        assert all(32<=ord(c)<127 for c in text) and '[' not in text and '%' not in text
        n=len(text);advances=[metric(c) for c in text]
        options.append(dict(po_id=record['po_id'],local_id=record['local_id'],
            jp=record['jp'],en_from_current_PO=text,record_offset=record['record_offset'],
            pointer_offset=record['pointer_offset'],source_record_hex=record['source_record_hex'],
            original_pointer_value=struct.unpack_from('<I',overlay,record['pointer_offset'])[0],
            EN_ascii_bytes=n,JP_CP932_bytes=len(record['jp'].encode('cp932')),
            explicit_rows=1,native_measure=n//2+2*(n&1),
            native_half_advance=12,quad_width=24,
            native_last_quad_right_exclusive=(n-1)*12+24,
            FONT_IMENU_scaled_v2_advances=advances,
            FONT_IMENU_scaled_v2_last_quad_right_exclusive=sum(advances[:-1])+24,
            same_record_consumer_calls=record['direct_record_argument_calls']))
    width=max(o['native_measure'] for o in options)*24
    assert width==432 and max(o['FONT_IMENU_scaled_v2_last_quad_right_exclusive'] for o in options)==429
    assert all(o['EN_ascii_bytes']<=50 and o['native_last_quad_right_exclusive']<=width
        and o['FONT_IMENU_scaled_v2_last_quad_right_exclusive']<=width for o in options)
    def guard(name,start,end):
        raw=elf[start-delta:end-delta]
        return dict(name=name,VA_start=start,VA_end_exclusive=end,file_offset=start-delta,
            original_hex=raw.hex(),sha256=digest(raw))
    spans=[('normal_scene_init',0x1988f0,0x198918),('normal_scene_construct_pair',0x198a80,0x198b44),
        ('choice_constructor',0x1d35d0,0x1d3750),('style_table',0x3e13e0,0x3e1410),
        ('style0_window_config',0x3e08b0,0x3e09b0),('style0_menu_template',0x3e0c60,0x3e0c90),
        ('window_create_textconfig',0x198578,0x19860c),('textconfig_create',0x1998c0,0x1999e0),
        ('grid_config',0x1923b0,0x192610),('font_window_initialization',0x330720,0x330884),
        ('font_encoding_init_caller',0x16e644,0x16e658),('font_encoding_init_store',0x330890,0x330958),
        ('choice_add',0x1d3190,0x1d32b8),('choice_measure',0x193520,0x1936d0),
        ('choice_render_and_resize',0x1d4000,0x1d41a8),('viewport_relayout',0x197850,0x197ac0),
        ('grid_viewport_clip',0x1921c0,0x1922b0),('grid_draw_reset_quad_step',0x191940,0x1919f0),
        ('native_quad_dimensions',0x331b14,0x331b58),('native_advance',0x32f3e0,0x32f588),
        ('debug_window9_select',0x34c150,0x34c1b8),('debug_window9_fullwidth',0x34c278,0x34c2a4),
        ('prompt_get_set',0x1d2ba0,0x1d2c40),('prompt_callback',0x1d42a0,0x1d4310),
        ('prompt_constructor',0x1d0f30,0x1d10e0),('message_style_table',0x3e04e0,0x3e04f0),
        ('message0_config',0x3dc0a0,0x3dc1a0),('message0_style',0x3dc600,0x3dc630),
        ('mode0_restore_caller',0x207b6c,0x207b7c),('mode3_enter_caller',0x207ca8,0x207ccc),
        ('mode0_second_init',0x198948,0x198964),('style3_config',0x3e0e40,0x3e0f40),
        ('style3_menu',0x3e1040,0x3e1070)]
    prompt=next(r for r in evidence['records'] if r['local_id']=='MES_01_02_00_494_EVE')
    prompt_text=prompt['target_en_from_current_PO']
    assert len(prompt_text)==36 and prompt_text.isascii() and '[' not in prompt_text
    result=dict(case='M1_02_00.BIN:choice_call@0x00012918',
        source_evidence_sha256=digest(evidence_path.read_bytes()),
        PO_catalog_sha256=evidence['po_catalog_sha256'],ELF_sha256=digest(elf),overlay_sha256=digest(overlay),
        menu_call=menu,options=options,
        prompt_untouched=dict(record_offset=0x51c80,local_id='MES_01_02_00_494_EVE',
            po_id=prompt['po_id'],JP=prompt['jp'],EN_from_current_PO=prompt_text,
            source_record_hex=prompt['source_record_hex'],source_pointer_offset=prompt['pointer_offset'],
            callback_VA=0x1d42a0,callback_mode=6,mode_reason='Original record byte+0x0C is 1.',
            message_style_index=0,table_VA=0x3e04e0,window_config_VA=0x3dc0a0,style_VA=0x3dc600,
            conditional_geometry=dict(grid_byte_columns=44,grid_rows=2,font_window_id=0,
                quad=[24,24],step=[25,27],native_last_quad=444,
                scaled_last_quad=sum(metric(c) for c in prompt_text[:-1])+24,nominal_width_pixels=550),
            status='hold_mode6_style_timing_pagination_not_proven',
            policy='Keep original JP; this two-option proposal does not approve the separate prompt consumer.'),
        template_path=dict(normal_init_VA=0x1988f0,init_argument=0,constructor_VA=0x1d35d0,
            table_VA=0x3e13e0,style_index=0,window_config_VA=0x3e08b0,menu_template_VA=0x3e0c60,
            textconfig_VA=0x3e08f4,textconfig_signed_words=list(struct.unpack_from('<17i',elf,0x3e08f4-delta)),
            grid_byte_columns=50,grid_rows=30,font_window_id=2,quad_width=24,quad_height=24,
            step_X=24,step_Y=26,encoding_initializer_mode=0,initial_window_48=0,initial_window_4C=1,
            exact_runtime_font_filename='not captured; native and enabled scaled_v2 branches both bounded'),
        geometry=dict(dynamic_width_fullcell_units=18,dynamic_viewport_byte_columns=36,
            dynamic_viewport_pixels=width,rows_per_option=[1,1],total_option_rows=2,template_row_gap=0,
            vertical_step_pixels=26,vertical_rows_unchanged_from_JP=True,
            FONT_IMENU_max_last_quad_right_exclusive=429,native_max_last_quad_right_exclusive=408,
            minimum_right_margin_pixels=3,manual_linebreaks_added=0,screen_pages_added=0,
            scope='Only plain options in this exact menu and current PO; no general line limit.'),
        caller_loop=dict(VA_start=base+0x12920,VA_end_exclusive=base+0x129b0,
            original_hex=overlay[0x12920:0x129b0].hex(),
            observation='Polls menu done/result and engine interruption status; no fixed deadline set in this slice.',
            timing_class='choice_result_poll_static_only',runtime_verified=False),
        native_instruction_guards=[guard(*s) for s in spans],
        active_patch_model=dict(path='scripts/imenu_spacing_patch.py',sha256=digest((ROOT/'scripts/imenu_spacing_patch.py').read_bytes()),
            metric_table_hex=table.hex(),formula='At quad=step=24 enabled ASCII advance equals metric; disabled native half advance=12.'),
        status='conditional_geometry_pass_style_path_hold_runtime_unverified',
        style_path_proven=False,
        alternate_style3_comparison=dict(window_config_VA=0x3e0e40,menu_template_VA=0x3e1040,
            grid=[50,30],quad=[24,24],step=[24,24],font_window_id=2,gap=0,
            note='Same horizontal bound survives style3; neither style is proven at case call.'),
        limits=['Normal-scene init style0 function existence does not prove it dominates this case; style path hold.',
            'No claim for every S01 menu, alternate UI mode, inline commands, dynamic names, prompt or dialogue timing.',
            'Encoding=0/halfwidth=0,1 follows common constructor; unexpected aliases/state mutation are not emulated.',
            'Candidate must retain exact two-option group and freeze current PO/source/code guards.',
            'Compiler must reproduce original CP932 byte-grid measurement; generic columns39 wrapping is inapplicable.',
            'No new runtime-fit or release acceptance; first game check remains required.'])
    (HERE/'choice_12918_profile_evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(case=result['case'],options=len(options),width=width,max_quad=429,status=result['status'])))

if __name__=='__main__':main()
