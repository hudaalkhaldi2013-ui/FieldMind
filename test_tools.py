import fieldmind_tools as _ft
# With the IBM ADK installed, a @tool returns a ToolResponse; unwrap .content so the same tests run locally and with the ADK.
def _wrap(f):
    def g(*a, **k):
        r = f(*a, **k)
        return r.content if hasattr(r, 'content') else r
    return g
for _n in ['list_locations','compute_rates','validate_sources','screen_mechanism','remaining_life','warning','suggest_next_inspection','check_warranty','compare_options','draft_request','post_sap_mock','inspection_report']:
    globals()[_n] = _wrap(getattr(_ft, _n))
def show(x): print(x)
v=validate_sources('L-07'); show(v); assert any('Coupon' in f for f in v['flags']) and v['sources']
m=screen_mechanism('L-07'); show(m); assert m['path']=='A_WALL_LOSS' and 'MIC' in m['referral']
r=remaining_life('L-07'); show(r); assert abs(r['remaining_life_years']-3.78)<0.02 and r['current_thickness_mm']==6.2 and r['min_required_thickness_mm']==4.5 and r['sources']
assert remaining_life('l07')['remaining_life_years']==r['remaining_life_years'] and remaining_life('C-04 L-07')['remaining_life_years']==r['remaining_life_years']
assert 'error' in remaining_life('XYZ')
w=warning('L-07'); show(w); assert w['warning'] and w['risk']=='High' and w['inspection_interval_years']==4.0
o=compare_options('L-07'); show(o); op=o['options']; assert op[0]['agent_view'].startswith('Recommended') and op[1]['agent_view'].startswith('Recommended')
assert compare_options('C-04')['location_id']=='L-07' and 'error' in remaining_life('C-04')
assert compare_options()['location_id']=='L-07'
assert [x['cost_sar'] for x in op]==[11250,95000,350000,1200000]
d=draft_request('L-07','A'); show(d); assert d['estimated_cost_sar']==11250
assert not post_sap_mock('FM-2026-0147','A','L-07','','','')['posted']
assert not post_sap_mock('FM-2026-0147','A','L-07','ENG-001','','')['posted']
assert post_sap_mock('FM-2026-0147','A','L-07','ENG-001','INSP-MGR-01','OPS-MGR-01')['posted']
n=suggest_next_inspection('L-07'); show(n); assert abs(n['suggested_within_years']-1.89)<0.05
assert suggest_next_inspection('L-03')['suggested_within_years'] is None
assert any('fouling' in f for f in validate_sources('L-07')['flags'])
r3=remaining_life('L-03'); show(r3); assert r3['remaining_life_years'] is None
show(screen_mechanism('L-10')); show(warning('L-10')); assert not warning('L-10')['warning']
for l in [x['location_id'] for x in list_locations()]:
    ww=warning(l); print(l, ww['warning'], ww.get('remaining_life_years'), ww['risk'])
w=check_warranty('C-04','2026-11-10'); show(w); assert w['status']=='active' and 'C' in w['covers_options']
assert check_warranty('C-07','2026-11-10')['status']=='expired'
assert check_warranty('P-04','2026-11-10')['status']=='expiring'
assert check_warranty('C-02','2026-11-10')['status']=='none'
oc=[x for x in op if x['option']=='C'][0]; assert oc['company_cost_sar']==0 and oc['warranty_covered']
oa=[x for x in op if x['option']=='A'][0]; assert oa['company_cost_sar']==11250
ir=inspection_report('L-07'); show(ir)
assert abs(ir['remaining_life']['years']-3.78)<0.02 and ir['risk']['warning'] and abs(ir['next_inspection']['within_years']-1.89)<0.05
assert ir['recommendation']['option']=='A' and ir['recommendation']['request']['request_id']=='FM-2026-0147' and 'DRAFT' in ir['status']
assert [x['cost_sar'] for x in ir['options']]==[11250,95000,350000,1200000]
assert inspection_report('L-07','C')['recommendation']['request']['warranty']['company_cost_sar']==0
assert inspection_report('L-03')['remaining_life']['years'] is None and inspection_report()['asset']['location_id']=='L-07'
assert 'error' in inspection_report('L-99')
import ast
src=open(_ft.__file__, encoding='utf-8').read(); tree=ast.parse(src)
tools={f.name for f in tree.body if isinstance(f,ast.FunctionDef) and any(getattr(d,'id',None)=='tool' for d in f.decorator_list)}
for f in tree.body:
    if isinstance(f,ast.FunctionDef):
        for n in ast.walk(f):
            if isinstance(n,ast.Call) and getattr(n.func,'id',None) in tools: raise AssertionError(f'{f.name} calls tool {n.func.id}')
print('No tool calls another tool')
print('ALL TESTS PASSED')
