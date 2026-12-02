"""E03 package checks. Run: python verify_E03.py (stdlib only). Does not certify site data or C06 app."""
from pathlib import Path
import csv,json,hashlib,math,zipfile,xml.etree.ElementTree as ET
P=Path(__file__).resolve().parent
def load(n): return json.loads((P/n).read_text(encoding='utf-8'))
def table(n):
 with (P/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def close(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-11,abs_tol=1e-14),(a,b)
def equal_cell(v,s):
 if v is None: assert s==''
 elif isinstance(v,bool): assert s==str(v).lower()
 elif isinstance(v,(int,float)):close(v,s)
 elif isinstance(v,dict):assert v==json.loads(s)
 else:assert v==s,(v,s)
m=load('manifest.json'); assert set(m['sha256'])=={str(p.relative_to(P)) for p in P.rglob('*') if p.is_file() and p.name!='manifest.json'}
assert all(sha(P/k)==v for k,v in m['sha256'].items()); print('Package SHA-256:',len(m['sha256']))
assert all(sha(P/k)==v for k,v in load('manifest_02.json')['sha256'].items()); print('Original 02 SHA-256: 6')
orig=load('02_calculation_annex.json'); j=load('C06_example_payload.json'); assert j['report_id']==orig['report_id']==m['report_id']
for coll in [j['sources'],j['input_data_version']['sources']]:
 for s in coll:
  if s.get('hash_status')=='verified_attachment':assert sha(P/s['path'])==s['sha256']
for n in j['evidence_manifest']+j['framework_mapping']:assert (P/n['file']).is_file()
assert isinstance(j['evidence_manifest'],list) and isinstance(j['framework_mapping'],list)
assert j['signature_timestamp'] is None and j['external_verification'] is None
fields=table('C06_report_fields.csv');assert len({r['field'] for r in fields})==len(fields);assert all(r['json_path'] for r in fields)
print('Fields:',len(fields),'unique; current paths + historical hashes OK')
obs={r['role']:r for r in table('example_observations.csv')}; rr=table('02_calculation_annex.csv');assert len(rr)==10; index={(r['comparison_id'],r['comparison_role']):r for r in rr};assert len(index)==10
pairs=[j['energy_results']]+j['energy_results']['scenarios']; originals=[orig['energy_results']]+orig['energy_results']['scenarios'];assert len(pairs)==5
for p,old in zip(pairs,originals):
 c=p['comparison']; assert c==old['comparison']; assert c['comparison_eligible'] is False
 for key in ['delta_energy_kWh','delta_carbon_kgCO2e','carbon_equivalent_kWh']:assert c[key] is None
 for role in ['baseline','recommended']:
  x=p[role]; i=x['inputs'];o=x['observations'];r=x['results']; f=x['factor_ids']; s=index[c['comparison_id'],role]
  assert r==old[role]['results']; assert x['condition_id']==obs[role]['condition_id'];assert o['report_id']==j['report_id']
  for key in ['source_row','target_ph','measured_ph','dose_actual_mg_L','volume_L','initial_ntu','ntu_5min','ntu_30min','removal_30_pct']:close(o[key],obs[role][key])
  close(o['removal_30_pct'],100*(1-o['ntu_30min']/o['initial_ntu']));close(i['stock_reagent_mass_mg'],o['dose_actual_mg_L']*o['volume_L']);close(i['stock_reagent_mass_mg'],o['stock_mass_mg']/o['stock_volume_mL']*o['stock_dose_mL']);assert o['ntu_30min']<=2
  for key in ['energy_pump_kWh','energy_grid_kWh','carbon_grid_kgCO2e','carbon_chemical_kgCO2e','carbon_total_kgCO2e','carbon_intensity_kgCO2e_m3']:assert r[key] is None
  assert r['carbon_aid_kgCO2e']==0 and x['item_status']['coagulant_aid']=='not_used';assert i['acid_volume_mL'] is None and i['base_volume_mL'] is None
  for key in ['Q_m3','V_m3','condition_id','source_row','scenario_id','comparison_role','factor_status','item_status']:equal_cell(x[key],s[key])
  for key in ['report_id','measured_ph','initial_ntu','ntu_30min','experiment_date']:equal_cell(o[key],s[key])
  for key in ['dose_actual_mg_L','stock_reagent_mass_mg','FeCl3_active_kg','pump_scope','jar_capacity','jar_count','acid_base_volume_record_available']:equal_cell(i.get(key),s[key])
  for key in ['energy_mix_kWh','energy_pump_kWh','energy_grid_kWh','carbon_mix_kgCO2e','carbon_grid_kgCO2e','carbon_FeCl3_kgCO2e','carbon_chemical_kgCO2e','carbon_aid_kgCO2e','C_partial_kgCO2e','carbon_total_kgCO2e','carbon_intensity_kgCO2e_m3']:equal_cell(r[key],s[key])
  equal_cell(r['C_partial_per_m3'],s['C_partial_kgCO2e_per_m3']);equal_cell(';'.join(r['C_partial_missing']),s['missing_ids'])
  for k in ['electricity','FeCl3','HCl','NaOH']:equal_cell(f[k],s[k+'_factor_id'])
  for key in ['comparison_id','comparison_eligible','delta_energy_kWh','delta_carbon_kgCO2e','carbon_equivalent_kWh','assumed_mixing_energy_difference_kWh','partial_subtotal_difference_kgCO2e','partial_subtotal_difference_pct']:equal_cell(c.get(key),s[key])
  for key in ['operator_confirmation_id','dose_input_id','rapid_input_id','slow_input_id','ph_input_id','pump_input_id','mixing_reference_scenario_id']:equal_cell(x['upstream_links'][key],s[key])
  equal_cell(x['basis']['type'],s['basis']);assert s['provenance']==('observed' if not x['scenario_id'] else 'assumed')
  assert json.loads(s['observed_or_predicted'])==old[role]['observed_or_predicted']
  if x['scenario_id']:
   mass=i['stock_reagent_mass_mg']*1e-6*(162.204/270.294 if '-HY-' in x['scenario_id'] else 1);e=30*(31/60)/1000/6; ef=0.336804 if x['scenario_id'].endswith('PK') else 0.985464
   close(i['FeCl3_active_kg'],mass);close(r['energy_mix_kWh'],e);close(x['factor_value'][f['FeCl3']]['value'],ef);close(r['carbon_mix_kgCO2e'],e*.4173);close(r['carbon_FeCl3_kgCO2e'],mass*ef);close(r['C_partial_kgCO2e'],e*.4173+mass*ef);close(r['C_partial_per_m3'],r['C_partial_kgCO2e']/x['Q_m3'])
  else:assert i['FeCl3_active_kg'] is None and r['C_partial_kgCO2e'] is None
 if p is not pairs[0]:
  b=p['baseline']['results']['C_partial_kgCO2e'];d=b-p['recommended']['results']['C_partial_kgCO2e'];close(c['partial_subtotal_difference_kgCO2e'],d);close(c['partial_subtotal_difference_per_m3'],d/.0005);close(c['partial_subtotal_difference_pct'],100*d/b);close(c['assumed_mixing_energy_difference_kWh'],0);print(c['comparison_id'],f'{100*d/b:.6f}%')
print('10 rows, four scenario pairs, original result values and null rules OK')
ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
for p in P.glob('*.xlsx'):
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  errors=[]
  for n in z.namelist():
   if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'):
    root=ET.fromstring(z.read(n));errors.extend((n,c.get('r'),c.findtext('m:v',namespaces=ns)) for c in root.findall('.//m:c[@t="e"]',ns))
  if p.name=='E03_탄소증빙_데이터대응표.xlsx': assert errors==[('xl/worksheets/sheet5.xml','B12','#NAME?')]
  else: assert not errors,(p,errors)
  print(p.name,'historical error retained' if errors else 'no cached error cells')
print('PASS — package checks only; not external certification or actual app verification')
