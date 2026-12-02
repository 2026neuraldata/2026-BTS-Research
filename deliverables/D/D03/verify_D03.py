"""Validate D03 package; Python standard library by default; --archive also requires openpyxl."""
import csv, hashlib, json, math, statistics, pathlib
root=pathlib.Path(__file__).resolve().parent
read=lambda n:list(csv.DictReader((root/n).open(encoding='utf-8-sig',newline='')))
hashfile=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=read('regional_comparison.csv'); raw=read('source/jar_original.csv'); assert len(a)==len(raw)==24
assert len({r['condition_id'] for r in a})==24
near=lambda x,y:math.isclose(float(x),float(y),rel_tol=1e-10,abs_tol=1e-10)
for r,s in zip(a,raw):
 for k,j in [('source_row','excel_row'),('target_ph','ph'),('measured_ph','adjusted_pH'),('dose_actual_mg_L','dose_mg_L'),('initial_ntu','original_NTU'),('ntu_5min','NTU_5min'),('ntu_30min','NTU_30min')]:assert near(r[k],s[j]),(k,r['condition_id'])
 x,y,z=(float(r[k]) for k in ('initial_ntu','ntu_5min','ntu_30min'));assert x>0
 for k,v in [('removal_5_pct',100*(x-y)/x),('removal_30_pct',100*(x-z)/x),('delta_ntu_30_minus_5',z-y),('delta_removal_pp_30_minus_5',100*(y-z)/x)]:assert near(r[k],v)
 assert r['change_class']==('increase' if z>y else 'decrease' if z<y else 'unchanged')
for n in ('residual_ntu.csv','removal_efficiency.csv'):
 b=read(n);assert len(b)==24
 for r,s in zip(a,b):assert all(r[k]==v for k,v in s.items())
for row in read('regional_summary.csv'):
 g=[r for r in a if r['site']==row['site']];assert len(g)==int(row['n_design_conditions'])==12
 for k in ('initial_ntu','ntu_5min','ntu_30min','removal_5_pct','removal_30_pct','delta_ntu_30_minus_5','delta_removal_pp_30_minus_5'):
  vals=[float(r[k]) for r in g]
  for suffix,fn in [('mean',statistics.mean),('min',min),('max',max)]:assert near(row[k+'_'+suffix],fn(vals))
 for c in ('increase','decrease','unchanged'):assert int(row[c+'_n'])==sum(r['change_class']==c for r in g)
b={r['condition_id']:r for r in a};m=read('matched_conditions.csv');assert len(m)==12
for r in m:
 e,g=(b[r[s+'_condition_id']] for s in ('eonyang','gulhwa'))
 for k in ('target_ph','dose_actual_mg_L'):assert near(e[k],g[k]) and near(e[k],r[k])
 for k in ('initial_ntu','ntu_30min','removal_30_pct','delta_ntu_30_minus_5','delta_removal_pp_30_minus_5'):
  assert near(r['eonyang_'+k],e[k]) and near(r['gulhwa_'+k],g[k]) and near(r['gulhwa_minus_eonyang_'+k],float(g[k])-float(e[k]))
f=read('figure_guide.csv');assert len(f)==18 and len({r['figure_id'] for r in f})==18
for r in f:assert hashfile(root/r['path'])==r['sha256']
manifest=json.loads((root/'manifest.json').read_text()); files={str(p.relative_to(root)):hashfile(p) for p in root.rglob('*') if p.is_file() and p.name!='manifest.json'};assert files==manifest['files_sha256']
print(f'PASS: 24 observations, 48 removal calculations, 12 matched pairs, 18 figure hashes, {len(files)} package hashes.')

# v1.1: optional independent external-source checks and sensitivity summaries.
import argparse, io, zipfile
parser=argparse.ArgumentParser(description='Validate D03 internally and optionally against external source files.')
parser.add_argument('--archive',type=pathlib.Path,help='Original 11/23 analysis ZIP; requires openpyxl for read-only Excel comparison')
parser.add_argument('--d01',type=pathlib.Path,help='Original GitHub D01 figure_index.csv')
parser.add_argument('--d02',type=pathlib.Path,help='Original GitHub D02 jar_conditions.csv')
args=parser.parse_args()
for row in read('regional_summary.csv'):
 g=[r for r in a if r['site']==row['site']]
 assert near(row['delta_ntu_30_minus_5_median'],statistics.median(float(r['delta_ntu_30_minus_5']) for r in g))
 for c in ('increase','decrease','unchanged'):assert near(row[c+'_pct'],100*int(row[c+'_n'])/len(g))
sens=read('settling_sensitivity.csv');assert len(sens)==4 and len({(x['site'],x['analysis_subset']) for x in sens})==4
for row in sens:
 g=[x for x in a if x['site']==row['site']]
 assert row['analysis_subset'] in ('all_observed','exclude_observation_note')
 subset=g if row['analysis_subset']=='all_observed' else [x for x in g if not x['observation_note']]
 assert row['excluded_source_rows']==';'.join(x['source_row'] for x in g if x not in subset)
 v=[float(x['delta_ntu_30_minus_5']) for x in subset];n=len(v)
 assert n==int(row['n_design_conditions'])
 assert int(row['increase_n'])==sum(x>0 for x in v) and int(row['decrease_n'])==sum(x<0 for x in v) and int(row['unchanged_n'])==sum(x==0 for x in v)
 assert near(row['increase_pct'],100*sum(x>0 for x in v)/n) and near(row['delta_ntu_mean'],statistics.mean(v)) and near(row['delta_ntu_median'],statistics.median(v))

def csvfile(path):
 with path.open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
def verify_d01(records):
 refs={x['figure_id']:x['figure_sha256'] for x in records};assert len(refs)==15
 for row in f:
  if row['figure_id'].startswith('Fig'):assert row['sha256']==refs[row['figure_id']]==hashfile(root/row['path'])
verify_d01(read('source/d01_figure_hashes_20261130.csv'))
selected=read('source/d02_selected_fields_20261130.csv');numeric={'source_row','target_ph','measured_ph','dose_actual_mg_L','initial_ntu','ntu_5min','ntu_30min','volume_L','rapid_rpm','rapid_min','slow_rpm','slow_min','hcl_stock_concentration_mol_L','naoh_stock_concentration_mol_L'}
def verify_d02(records,fields):
 refs={x['condition_id']:x for x in records};assert len(records)==len(refs)==24 and set(refs)==set(b)
 for row in a:
  ref=refs[row['condition_id']]
  for k in fields:
   assert (near(row[k],ref[k]) if k in numeric else row[k]==ref[k]),(row['condition_id'],k)
verify_d02(selected,list(selected[0]))
print('PASS: D01 15 recorded reference hashes, D02 24 selected-field records, 4 sensitivity subsets and summary medians/rates.')
if args.archive:
 import openpyxl
 assert hashfile(args.archive)==manifest['source_archive_sha256']
 with zipfile.ZipFile(args.archive) as z:
  assert z.testzip() is None
  original=z.read('BTS/00_Source/experiment_original.xlsx')
  assert hashlib.sha256(original).hexdigest()==a[0]['source_sha256']
  assert z.read('BTS/Phase_01_Validation/data/jar_original.csv')==(root/'source/jar_original.csv').read_bytes()
  for row in f:
   if row['figure_id'].startswith('Fig'):assert z.read(row['source_archive_path'])==(root/row['path']).read_bytes()
  wb=openpyxl.load_workbook(io.BytesIO(original),read_only=True,data_only=True)
  rows=list(wb['Jar Test'].values)
  for row in a:
   x=rows[int(row['source_row'])-1]
   for k,i in [('target_ph',13),('measured_ph',18),('dose_actual_mg_L',12),('initial_ntu',5),('ntu_5min',25),('ntu_30min',26)]:assert near(row[k],x[i]),(row['condition_id'],k)
   assert near(row['volume_L'],x[4]/1000) and near(row['dose_actual_mg_L'],x[8]/x[9]*x[11]/(x[4]/1000))
   assert row['site']=={'언양':'Eonyang','굴화':'Gulhwa'}[x[2]] and row['observation_note']==(x[30] or '')
   assert row['experiment_date']==(x[1].date().isoformat() if x[1] else '')
   assert near(row['removal_5_pct'],100*x[27]) and near(row['removal_30_pct'],100*x[28])
  wb.close()
  lm=list(csv.DictReader(io.StringIO(z.read('BTS/Phase_05_Validation/results/tables/model_LOOCV_metrics.csv').decode('utf-8-sig'))))
  for site,model,mae in [('언양','quadratic',0.412),('굴화','linear',1.436)]:
   vals=[q for q in lm if q['region']==site and q['target']=='NTU_30min'];best=min(vals,key=lambda q:float(q['LOOCV_MAE']));assert best['model']==model and round(float(best['LOOCV_MAE']),3)==mae
 print('PASS: external archive SHA-256, original Excel and 24 observed conditions, 24 doses, 48 removal rates, raw CSV, 15 original PNGs, LOOCV MAE.')
else:print('SKIP: external archive not supplied.')
if args.d01:
 verify_d01(csvfile(args.d01));print('PASS: independently supplied D01 index 15 hashes.')
else:print('SKIP: external D01 full CSV not supplied; used reference extraction.')
if args.d02:
 records=csvfile(args.d02);verify_d02(records,list(selected[0]));refs={x['condition_id']:x for x in records}
 for row in a:
  for k in ('removal_5_pct','removal_30_pct','dose_nominal_level_mg_L'):assert near(row[k],refs[row['condition_id']][k])
  for k in ('observation_note','source_id','source_sha256'):assert row[k]==refs[row['condition_id']][k]
 print('PASS: independently supplied D02 CSV contents (selected fields and removal rates). SHA-256:',hashfile(args.d02))
else:print('SKIP: external D02 full CSV not supplied; used reference extraction.')
