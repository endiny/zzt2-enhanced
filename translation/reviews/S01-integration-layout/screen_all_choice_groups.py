"""Apply the bounded style0 plain-option model to all eleven S01 menus."""
import json
from pathlib import Path
from probe_choice_12918 import ROOT,HERE,digest,metric_table

def main():
    source=HERE/'source_consumer_evidence.json'
    evidence=json.loads(source.read_text(encoding='utf-8'))
    for name,sha in evidence['po_catalog_sha256'].items():
        assert digest((ROOT/'translation/catalogs/en'/name).read_bytes())==sha
    by_record={r['record_offset']:r for r in evidence['records']}
    table=metric_table()
    def metric(c):
        at=ord(c)-32
        return 12+((table[at//2]>>(4*(at&1)))&15)
    menus=[]
    for menu in evidence['choice_evidence']['resolved']:
        options=[]
        for option in menu['options']:
            record=by_record[option['record_offset']];text=record['target_en_from_current_PO']
            plain=all(32<=ord(c)<127 for c in text) and '[' not in text and '%' not in text
            n=len(text)
            options.append(dict(po_id=record['po_id'],record_offset=record['record_offset'],
                jp=record['jp'],en_from_current_PO=text,plain=plain,bytes=n,
                native_measure=n//2+2*(n&1) if plain else None,
                native_last_quad=(n-1)*12+24 if plain else None,
                scaled_last_quad=sum(metric(c) for c in text[:-1])+24 if plain else None))
        assert all(o['plain'] for o in options)
        width=max(o['native_measure'] for o in options)*24
        max_end=max(max(o['native_last_quad'],o['scaled_last_quad']) for o in options)
        fit=width<=600 and max_end<=width and all(o['bytes']<=50 for o in options) and len(options)<=15
        menus.append(dict(call_offset=menu['call_offset'],options=options,
            native_viewport_pixels=width,byte_viewport_columns=width//12,
            max_quad_right_exclusive=max_end,right_margin_pixels=width-max_end,
            rows=len(options),rows_per_option=[1]*len(options),
            native_branch_and_scaled_branch_fit=fit,style0_path_static_runtime_unverified=True))
    consumers={}
    for menu in menus:
        for option in menu['options']:consumers.setdefault(option['po_id'],[]).append(menu['call_offset'])
    failed={m['call_offset'] for m in menus if not m['native_branch_and_scaled_branch_fit']}
    for menu in menus:
        blocking=sorted({call for o in menu['options'] for call in consumers[o['po_id']] if call in failed})
        menu['shared_key_failed_consumer_calls']=blocking
        menu['bounded_options_candidate']=menu['native_branch_and_scaled_branch_fit'] and not blocking
        menu['integration_allowed']=False
        menu['status']='conditional_geometry_candidate_style_path_hold' if menu['bounded_options_candidate'] else 'hold'
    result=dict(scope='11 direct S01 menus /28 unique option records',
        source_evidence_sha256=digest(source.read_bytes()),PO_catalog_sha256=evidence['po_catalog_sha256'],
        model_evidence='choice_12918_profile_evidence.json',menus=menus,
        summary=dict(menus=len(menus),raw_geometry_pass=sum(m['native_branch_and_scaled_branch_fit'] for m in menus),
            candidates_after_shared_consumer_closure=sum(m['bounded_options_candidate'] for m in menus),
            candidate_option_keys=[o['po_id'] for m in menus if m['bounded_options_candidate'] for o in m['options']],
            integration_allowed=False,style_path_proven=False,all_prompt_and_message_layouts_approved=False),
        limits=['Static normal scene style0 path, not capture or proof of arbitrary alternate UI state.',
            'No padding, shortening, reflow, added LF or PO edits.',
            'Geometry failure is a conservative full-quad failure, not observed visible clipping.',
            'Prompt/message consumers remain separately pending.'])
    (HERE/'all_choice_groups_screening.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['summary']))

if __name__=='__main__':main()
