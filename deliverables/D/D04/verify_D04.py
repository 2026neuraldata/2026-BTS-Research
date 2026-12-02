#!/usr/bin/env python3
import argparse,csv,hashlib,json,math,pathlib,collections,statistics,zipfile
from decimal import Decimal as D
P=pathlib.Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--original',type=pathlib.Path);p.add_argument('--d03',type=pathlib.Path);a=p.parse_args()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(n):
 with (P/n).open(encoding='utf-8-sig',newline='') as f:
  r=csv.DictReader(f);assert len(r.fieldnames)==len(set(r.fieldnames));rs=list(r);assert all(None not in x and None not in x.values() for x in rs);return rs
def j(n):return json.loads((P/n).read_text())
def near(x,y):return math.isclose(float(x),float(y),rel_tol=1e-10,abs_tol=1e-10)
m=j('manifest.json'); files={str(x.relative_to(P)) for x in P.rglob('*') if x.is_file() and x.name!='manifest.json'};assert files==set(m['sha256']);assert all(sha(P/k)==v for k,v in m['sha256'].items());print('PASS manifest',len(files))
s=j('coverage_summary.json');raw=read('source/national_original.csv');r=read('facility_inventory.csv');mapping=j('source_mapping.json');assert len(raw)==len(r)==s['inventory_records']==4556 and len(raw[0])==60;assert sha(P/'source/national_original.csv')==s['national_sha256'];assert len({tuple(x.values()) for x in raw})==len(raw);assert len({x['facility_id'] for x in r})==len(r);assert {x['field'] for x in read('data_dictionary.csv')}==set(r[0]);assert len({(x['시도'],x['구군'],x['시설명'],x['소재지']) for x in raw})==len(raw)
if a.original:assert sha(a.original)==s['national_sha256'];print('PASS uploaded original byte-identical')
q=['bod','toc','ss','tn','tp'];src={x['source_id']:x for x in read('facility_sources.csv')};flags=collections.Counter();addr=collections.Counter(x['소재지'] for x in raw if x['소재지'].strip());
for i,(x,y) in enumerate(zip(raw,r),2):
 assert int(y['source_row'])==i and int(y['source_record_number'])==i-1
 assert y['facility_id']=='D04-NAT-'+hashlib.sha256('|'.join(x[k] for k in ['시도','구군','시설명','소재지']).encode()).hexdigest()[:16]
 assert all(y[k]==x[v] for k,v in mapping.items()),i
 assert y['source_id']=='NAT' and y['source_url']==src['NAT']['url'];assert y['portal_update_date']=='2026-09-10' and y['reference_date_or_year']=='2025-12-31' and y['catalog_time_range']=='2015-2024'
 assert all(y[k]=='' for k in ['latitude','longitude','inlet_ph','inlet_turbidity_ntu','predicted_ph','predicted_dose_mg_L']);assert y['prediction_status']=='not_run' and y['validation_status']=='not_validated';assert y['coordinate_status']=='not_acquired'
 assert (y['map_status']=='address_candidate_unverified')==bool(x['소재지'].strip());assert D(y['capacity_reported'])>0
 for k in ['capacity_reported','flow_reported_m3_day','outflow_reported_m3_day']+[f'{b}_{k}_mg_L' for b in ['inlet','outlet'] for k in q]:assert D(y[k]).is_finite() and D(y[k])>=0
 assert D(x['시설용량'])==sum(D(x[k]) for k in ['물리적용량','생물학적용량','고도용량']);assert abs(D(x['유입하수량'])-sum(D(x[k]) for k in ['물리적유입하수량','생물학적유입하수량','고도유입하수량']))<=D('.1');assert abs(D(x['방류량'])-sum(D(x[k]) for k in ['물리적방류량','생물학적방류량','고도방류량']))<=D('.1')
 f=set(y['qc_flag'].split(';')); assert ('address_missing' in f)==(not x['소재지'].strip());assert ('shared_address_text' in f)==(bool(x['소재지'].strip()) and addr[x['소재지']]>1);assert ('zero_inflow_unverified' in f)==(D(x['유입하수량'])==0);assert ('zero_outflow_unverified' in f)==(D(x['방류량'])==0);assert ('inflow_above_capacity_reported' in f)==(D(x['유입하수량'])>D(x['시설용량']));assert ('inlet_zero_meaning_unverified' in f)==any(D(y[f'inlet_{k}_mg_L'])==0 for k in q);assert ('outlet_zero_meaning_unverified' in f)==any(D(y[f'outlet_{k}_mg_L'])==0 for k in q);assert ('district_missing' in f)==(not x['구군']);assert ('process_missing' in f)==(not x['처리방법']);flags.update(f-{'none_not_independent_validation'})
assert flags==s['qc_counts'];print('PASS raw mapping',len(r)*len(mapping),'values; all IDs, QC, component sums, missing fields')
cov=read('coverage_by_region.csv');assert len(cov)==len({x['시도'] for x in raw})==17;assert {x['region_label'] for x in cov}=={x['시도'] for x in raw}
for c in cov:
 g=[x for x in r if x['region_label']==c['region_label']];assert len(g)==int(c['facility_records']);assert int(c['address_candidates'])==sum(bool(x['address'].strip()) for x in g);assert int(c['positive_all_five_inlet_records'])==sum(all(D(x[f'inlet_{k}_mg_L'])>0 for k in q) for x in g);assert int(c['lab_site_links'])==sum(bool(x['lab_site_id']) for x in g);assert int(c['facility_inlet_quality_records'])==len(g);assert c['verified_coordinates']=='0'
assert sum(int(c['facility_records']) for c in cov)==4556;assert sum(int(c['address_candidates']) for c in cov)==s['address_candidates']==4551;assert sum(int(c['positive_all_five_inlet_records']) for c in cov)==s['positive_all_five_inlet_records']==4533
print('PASS coverage 17 regions; 4551 address candidates; 4533 all-positive inlet records')
lab=read('source/D03_regional_comparison.csv');links=read('lab_site_links.csv');assert len(lab)==24 and len(links)==2 and sum(bool(x['lab_site_id']) for x in r)==2
for l in links:
 site=l['lab_site_id'];g=[x for x in lab if x['site']==site];assert len(g)==12;assert l['prediction_allowed']=='no' and l['sampling_point_verified']=='no';y=next(x for x in r if x['facility_id']==l['facility_id']);assert y['lab_site_id']==site;assert str(y['source_row'])==l['national_source_row'];assert y['address']==l['national_address'];assert y['flow_reported_m3_day']==l['national_inflow_reported'];d=[round(float(x['ntu_30min'])-float(x['ntu_5min']),10) for x in g];i=[float(x['initial_ntu']) for x in g];res=[float(x['ntu_30min']) for x in g];rem=[100*(a-b)/a for a,b in zip(i,res)]
 for k,v in {'n_jar':len(g),'initial_ntu_min':min(i),'initial_ntu_max':max(i),'initial_ntu_mean':statistics.mean(i),'residual_30_ntu_mean':statistics.mean(res),'removal_30_pct_mean':statistics.mean(rem),'rebound_n':sum(v>0 for v in d),'rebound_pct':100*sum(v>0 for v in d)/12,'delta_ntu_mean':statistics.mean(d),'delta_ntu_median':statistics.median(d)}.items():assert near(l[k],v),(site,k)
 assert all(near(x['removal_30_pct'],v) for x,v in zip(g,rem))
if a.d03:
 assert sha(a.d03)==s['d03_zip_sha256'];z=zipfile.ZipFile(a.d03);assert z.testzip() is None
 for n in ('regional_summary.csv','regional_comparison.csv','facility_context.csv','settling_sensitivity.csv'):assert z.read('D03/'+n)==(P/'source'/('D03_'+n)).read_bytes()
 print('PASS D03 byte comparison 4 files')
assert all(x['execution_status']=='not_run' for x in read('c08_acceptance_tests.csv'))
print('PASS D03 links and 24 observations; C08 tests not run')
print('PASS D04 data integrity. Coordinates, source units/period, actual sample matching, predictions and live app not validated.')
# v1.1: registry links and on-demand gating
import re
reg=read('geocoding_registry.csv');assert len(reg)==4556 and len({x['facility_id'] for x in reg})==4556
idx={x['facility_id']:x for x in r};assert set(idx)=={x['facility_id'] for x in reg}
pre=collections.Counter(); pc=collections.Counter(); candidates=0
for z in reg:
 y=idx[z['facility_id']];a0=y['address'];assert z['original_address']==a0==z['query_address'];assert z['region_label']==y['region_label'] and z['facility_name']==y['facility_name'];assert z['query_source_id']==('NAT' if a0.strip() else '')
 f=set(filter(None,z['preflight_flags'].split(';')));expected={k for k,v in [('missing_address',not a0.strip()),('no_number',bool(a0.strip() and not re.search(r'\d',a0))),('shared_address',bool(a0.strip() and addr[a0]>1))] if v};assert f==expected;assert int(z['shared_address_count'])==addr.get(a0,0);assert z['preflight_status']==('manual_review_required' if f else 'eligible_on_demand');pre.update([z['preflight_status']]);pc.update(f)
 assert z['runtime_status']=='not_requested' and z['latitude']==z['longitude']=='' and z['facility_location_verified']=='no'
 if z['manual_address_candidate']:assert not a0.strip() and z['manual_candidate_source_url'] in {x['url'] for x in src.values()};candidates+=1
assert pre=={'eligible_on_demand':4368,'manual_review_required':188};assert pc=={'missing_address':5,'no_number':142,'shared_address':63};assert candidates==2
assert s['runtime_eligible_records']==4368 and s['manual_review_records']==188 and s['runtime_geocoded_records']==0 and s['all_facilities_mapped_verified'] is False
for c in cov:
 g=[z for z in reg if z['region_label']==c['region_label']];assert int(c['runtime_eligible_records'])==sum(z['preflight_status']=='eligible_on_demand' for z in g);assert int(c['manual_review_records'])==sum(z['preflight_status']=='manual_review_required' for z in g);assert c['runtime_geocoded_records']=='0'
alt=read('geocoding_lab_address_alternatives.csv');assert len(alt)==2
for x in alt:
 l=next(l for l in links if l['facility_id']==x['facility_id']);assert x['national_address']==l['national_address'] and x['alternative_address']==l['local_table_address'] and x['status']=='manual_review_only'
assert len(read('c08_acceptance_tests.csv'))==22
print('PASS runtime registry 4556/4556; 4368 request candidates, 188 review; 2 manual address candidates; 22 C08 tests not_run')
