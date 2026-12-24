"""Static checks for the public repository. No network or private evaluation data required.
Run from the complete checkout; --inventory is for an explicitly partial review copy.
--release validates the selected manifest (defaults to the 11/30 C03 submission review).
"""
import argparse,csv,fnmatch,hashlib,json,posixpath,re,subprocess,sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote,urlsplit
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--release',action='store_true');ap.add_argument('--manifest',default='docs/C03_PATCH_MANIFEST_20261130.json');ap.add_argument('--inventory',type=Path,help='verified remote path inventory for partial review only');a=ap.parse_args()
errors=[]
def fail(msg):errors.append(msg)
def read(p):return (ROOT/p).read_text(encoding='utf-8-sig')
def jsonfile(p):return json.loads(read(p))
files={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.relative_to(ROOT).parts and '__pycache__' not in p.relative_to(ROOT).parts}
# On a real checkout inspect tracked files, not local untracked private development files.
if (ROOT/'.git').exists():
 files=set(subprocess.check_output(['git','-C',str(ROOT),'ls-files','-z']).decode().strip('\0').split('\0'))
 if a.inventory:ap.error('--inventory is only for a partial review copy')
inventory=files|set(json.loads(a.inventory.read_text())) if a.inventory else files
# Two unchanged public figure bundles already in P03 at d3bf137.
# Only their exact paths AND bytes qualify. New or modified archives still fail.
poster_archives = {
 'deliverables/P/P03/materials/figures_EN.zip': 'e817b28df620bc7fee82b4fa4b0daafd3f980708735ac04d22de17ff020e00cb',
 'deliverables/P/P03/materials/figures_KR.zip': '97238181ed4be90edc9045700f31edff0e437752ed0c61393f4a3773eebdfb4f',
}
for path in sorted(files):
 if path in poster_archives:
  archive=ROOT/path
  if archive.is_symlink() or not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest()!=poster_archives[path]:
   fail('changed or missing P03 archive: '+path)
  continue
 name=posixpath.basename(path)
 bad=['questions.jsonl','gold.jsonl','source_page_mapping.csv','scoring_rubric.md','split_manifest.csv','calibration_data.jsonl','calibration_split.csv','*responses.jsonl','*judge_scores.csv','human_scores.csv','human_judge_comparison.csv','pairwise_results.csv','judge_selection_data.jsonl','judge_selection_questions.jsonl','candidate_judge_outputs.jsonl','approved_reference_scores.csv','judge_blind.jsonl','judge_run_log.csv','response_score_differences.csv','run_logs.jsonl','access_control_check.csv','pilot_errors.csv','error_analysis.csv','judge_prompt*.md','judge_comparison.csv','L03_judge_packet_*.md','L03_judge_prompt.md','selection_gold*.md','selection_questions*.md','search_eval.json','eval_search.py','test_logic.py','literature_pages.json.gz','pages.json.gz','*.pem','*.key']
 if name.lower().endswith('.zip') or any(fnmatch.fnmatchcase(name,x) for x in bad) or (name.startswith('.env') and name!='.env.example') or {'private','raw_sources'}&set(path.split('/')):fail('private/secret candidate path: '+path)
 if path.endswith(('.md','.csv','.json','.yaml','.py','.txt','.toml','.bat','.html')):
  try:s=read(path)
  except (UnicodeError,OSError):fail('unreadable text: '+path);continue
  if re.search(r'(?:sk-ant-[A-Za-z0-9_-]{25,}|sk-proj-[A-Za-z0-9_-]{25,}|AIza[0-9A-Za-z_-]{35})',s):fail('possible credential: '+path)
 if path.endswith('.html') and '<img id="qr" src="data:image/png;base64,' in s:
  fail('keep the embedded booth QR in private/: '+path)
 if not path.endswith('.md'):continue
 for m in re.finditer(r'\]\(([^\s)]+)\)',s):
  link=m.group(1);u=urlsplit(link);p=unquote(u.path)
  prefix='/2026neuraldata/2026-BTS-Research/'
  if u.netloc=='github.com' and p.startswith(prefix):
   pp=p[len(prefix):].split('/',2)
   if len(pp)<3 or pp[0] not in ('blob','tree') or pp[1]!='main':continue # immutable refs checked separately by release review
   target=pp[2].rstrip('/')
  elif u.scheme or u.netloc or not p:continue
  else:target=posixpath.normpath(posixpath.join(posixpath.dirname(path),p))
  if target not in inventory and not any(x.startswith(target+'/') for x in inventory):fail(f'broken repository link: {path} -> {target}')
# The HTML tables link each assignment to one shared page per task.
cfg=jsonfile('config.yaml')
tasks=list(csv.DictReader(read('management/tasks.csv').splitlines()))
detail_dir=cfg['tracking']['task_detail_dir']
expected=Counter((t['id'],f"{detail_dir}/{t['id']}.md") for t in tasks
                 if not t['id'].startswith('H') for owner in t['owner'].split(';'))
links=re.findall(r'<a href="([^"]+)"><strong>([^<]+)</strong></a>',read('docs/TEAM_TASKS.md'))
actual=Counter((label,posixpath.normpath(posixpath.join('docs',href))) for href,label in links)
if actual!=expected:fail('task ID links do not match the assignment ledger')
# The two progress tables cover every ID once, including the historical records.
progress_expected=Counter((t['id'],f"{detail_dir}/{t['id']}.md") for t in tasks)
progress_links=re.findall(r'^\| [^|]*?\[\*\*([A-Z][0-9]+(?:-[0-9]+)?)\*\*\]\(([^)]+)\) \|',read('PROGRESS.md'),re.M)
if Counter(progress_links)!=progress_expected:fail('progress ID links do not match the task ledger')
detail_paths=sorted(path for path in files if posixpath.dirname(path)==detail_dir and path.endswith('.md'))
if set(detail_paths)!={path for _,path in progress_expected}:fail('missing, untracked or obsolete task detail page')
for task_id,path in progress_expected:
 section='기존-성과' if task_id.startswith('H') else '전체-실행-업무'
 backlink=posixpath.relpath('PROGRESS.md',detail_dir)+'#'+section
 if path in files and f']({backlink})' not in read(path):fail('missing progress link: '+path)
# The period field is a date or a date range in both views and each detail page.
def period(row):
 return row['start'] if row['start']==row['due'] else row['start']+'–'+row['due']
periods={t['id']:period(t) for t in tasks}
for task_id,path in progress_expected:
 if path in files:
  lines=read(path).splitlines()
  data_rows=[s for s in lines if s.startswith('| ') and s.endswith(' |')]
  if len(data_rows)<2 or data_rows[1].split('|')[2].strip()!=periods[task_id]:fail('detail period: '+task_id)
for line in read('PROGRESS.md').splitlines():
 match=re.match(r'^\| [^|]*?\[\*\*([A-Z]\d+(?:-\d+)?)\*\*\]',line)
 if match and line.split('|')[4].strip()!=periods.get(match[1]):fail('progress period: '+match[1])
for line in read('docs/TEAM_TASKS.md').splitlines():
 match=re.search(r'<strong>([A-Z]\d+(?:-\d+)?)</strong>',line)
 if match:
  cells=re.findall(r'<td [^>]+>(.*?)</td>',line)
  if len(cells)!=5 or cells[3]!=periods.get(match[1]):fail('team period: '+match[1])
# Current instructions: targeted regressions, not an exhaustive semantic proof.
checks={
 'management/tasks.csv':['단체방에는 완료 안내만','팀장 통제 경로로 제출','팀장 전용'],
 'docs/TEAM_TASKS.md':['단체방에는 완료 안내만','비공개 업무는 별도 통제 경로'],
 'docs/EVALUATION_ACCESS_CONTROL.md':['단체방에는 완료 안내','팀장만 비공개 최종 자료 접근'],
 'docs/EVALUATION_PROTOCOL.md':['단체방은 비공개 산출물 완료 안내만','후보/개발자에게 전달 금지','정답이나 근거 누락/오류 1점'],
 'deliverables/L/L01/README.md':['팀장 전용'],
 'deliverables/E/E01/formulas.md':['교반 절감 0(동일 조건 확인 시)','제조량·농도는 다음 주 확인한다.'],
 'deliverables/L/L01/submission_manifest.json':['to public GitHub before evaluation','authorized_evaluation_custodians_only'],
 'deliverables/C/C01/evaluation_handoff.json':['confirm localhost-only presentation']}
for path in detail_paths:checks[path]=checks['docs/TEAM_TASKS.md']
for p,phrases in checks.items():
 for phrase in phrases:
  if phrase in read(p):fail('known obsolete instruction: '+p)
# Current meeting instructions only; dated history and immutable manifests excluded.
current_paths=['README.md','config.yaml','management/tasks.csv','docs/TEAM_TASKS.md','docs/ROADMAP.md','docs/DECISIONS.md','docs/DOCUMENT_CONTROL.md','docs/EVALUATION_PROTOCOL.md','docs/PDF_EVIDENCE_SPEC.md','docs/POSTER_PLAN.md','deliverables/C/C01/evaluation_handoff.json','deliverables/L/L02/evaluation_config.json','deliverables/L/L03/judge_config.json']
obsolete=['조건부 DSPy','optional DSPy','optionally optimize with DSPy','DSPy 적용 시','외부 QR 사용 결정 시','QR 사용 여부','직접/간접 활용 조건 확정']
for path in current_paths+detail_paths:
 for phrase in obsolete:
  if phrase in read(path):fail('obsolete meeting instruction: '+path+' : '+phrase)
# Date/dependency validation on current source ledger, works in review copy too.
from datetime import datetime
year=cfg['project']['year'];by={t['id']:t for t in tasks}
def dt(s):return datetime.strptime(f'{year}/{s}','%Y/%m/%d').date()
if len(by)!=len(tasks):fail('duplicate task IDs')
allowed={'cancelled','planned','in_progress','review','done','blocked','conditional','deferred','artifact_present','reported'}
for t in tasks:
 try:
  start,end=dt(t['start']),dt(t['due'])
  if start>end:fail('reversed date: '+t['id'])
  exception=cfg['dates'].get('non_working_period_exceptions',{}).get(t['id'])
  within_exception=exception and dt(exception['start'])<=start<=end<=dt(exception['end'])
  reported=cfg['dates'].get('completion_report_dates',{}).get(t['id'])
  record_only=reported and t['status']=='done' and t['start']==t['due']==reported
  if reported and not record_only:fail('inconsistent completion report: '+t['id'])
  if not record_only and not within_exception and any(start<=dt(x['end']) and end>=dt(x['start']) for x in cfg['dates']['non_working_periods']):fail('pause overlap: '+t['id'])
  if t['status'] not in allowed:fail('unknown task status: '+t['id'])
  for dep in filter(None,t['dependencies'].split(';')):
   if dep not in by:fail('missing dependency: '+dep)
   elif t['status']!='cancelled' and by[dep]['status']=='cancelled':fail('active task depends on cancelled task: '+t['id']+' -> '+dep)
   elif dt(by[dep]['due'])>end:fail('dependency deadline after task: '+t['id'])
 except (ValueError,KeyError) as e:fail(str(e))
# Current instructions only: dated records and immutable manifests are history.
if by.get('G03',{}).get('status')!='cancelled':fail('G03 must remain cancelled')
if by.get('G03',{}).get('dependencies')!='G02':fail('G03 history dependency must be G02 only')
if '11/29' in cfg['dates']['meeting_days']:fail('Cancelled meeting remains in meeting_days')
if '취소' not in by.get('G03',{}).get('title',''):fail('G03 cancellation title missing')
milestones=list(csv.DictReader(read('management/milestones.csv').splitlines()))
g04=by.get('G04',{})
g04_m=[x for x in milestones if 'G03 이관 안건' in x.get('title','')]
if len(g04_m)!=1:fail('milestones must contain exactly one current G04 row')
elif g04_m[0]['date']!=g04.get('due') or not g04_m[0]['title'].startswith(g04.get('due','')+' 회의'):
 fail('milestones G04 date/title mismatch with task ledger')
if periods.get('G07')!='12/26–12/27' or by['G07']['due']!=cfg['dates']['materials_freeze']:
 fail('G07 schedule and presentation materials deadline must agree')
schedule_paths=['README.md','PROGRESS.md','docs/TEAM_TASKS.md','docs/ROADMAP.md','docs/DECISIONS.md','docs/EVALUATION_PROTOCOL.md','docs/EVALUATION_ACCESS_CONTROL.md','docs/PDF_EVIDENCE_SPEC.md','docs/DOCUMENT_CONTROL.md','docs/POSTER_PLAN.md','deliverables/C/C01/README.md']
schedule_paths+=['docs/DEMO.md','docs/MONITOR.md','docs/FINAL_EVENT.md','deliverables/C/C07/README.md','deliverables/C/C08/README.md','deliverables/C/C09/README.md','deliverables/C/C10/README.md','deliverables/E/E05/README.md','management/milestones.csv','templates/demo_check.csv']
for path in schedule_paths+detail_paths:
 text=read(path)
 # Check for superseded assignments, allowing individual study and packing.
 for phrase in ['12/23 보고','12/27 G06','12/28 점검 전용','12/28 최종 점검','12/26 오전','12/27 17:00','12/26 08:30','12/28 14:30','12/28 17:30']:
  if phrase in text:fail('obsolete preparation instruction: '+path+' '+phrase)
 for notice in re.findall(r'12/28[^.\n|]*',text):
  if re.search(r'업무·점검 없음|전원 업무 없음|기기 시험 진행|리허설 실시|^12/28\s*(?:P05|G06|G07)\b',notice):
   fail('obsolete 12/28 instruction: '+path)
 for phrase in ['meeting_1129.md','G03/C07','G03/C09','G02/G03','G03 확인 결과','G03 실행 범위 확인','11/29 제출할 실제 PDF','11/28–11/29']:
  if phrase in text:fail('obsolete schedule instruction: '+path+' : '+phrase)
 for line in text.splitlines():
  # Explicit cancellation/transfer notices are allowed; affirmative meeting instructions are not.
  if re.search(r'G03.{0,12}(?:참석|회의 개최|회의 진행|회의록 제출|통과 후|승인 후)',line) and not re.search(r'취소|이관|금지|아님',line):
   fail('cancelled meeting execution instruction: '+path)
for t in tasks:
 if t['status']!='cancelled' and 'meeting_1129.md' in t['deliverables']:fail('cancelled meeting minutes required: '+t['id'])
 g04_due=next(x['due'] for x in tasks if x['id']=='G04')
 if dt(t['due'])<dt(g04_due) and 'G04' in t['dependencies'].split(';'):fail('task due before G04 depends on G04: '+t['id'])
seen=set();visiting=set()
def visit(k):
 if k in visiting:fail('cycle: '+k);return
 if k in seen:return
 visiting.add(k)
 for dep in filter(None,by[k]['dependencies'].split(';')):
  if dep in by:visit(dep)
 visiting.remove(k);seen.add(k)
for k in by:visit(k)
try:subprocess.run([sys.executable,str(ROOT/'scripts/update_trackers.py'),'--check'],check=True)
except subprocess.CalledProcessError:fail('generated task views out of sync')
# Baseline dataset integrity; exact repository paths from current config
for k in ['jar','dictionary']:
 p=cfg['data'][k+'_path'];expected=cfg['data'][k+'_sha256']
 if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=expected:fail('data hash mismatch: '+p)
# Only public corpus paths are accessible here; textbooks checked in authorized internal copies.
corpus=jsonfile('deliverables/L/L02/corpus_manifest.json')
# Actual config has private evaluation file pointers; never demand their presence in public repo.
eval_cfg=jsonfile('deliverables/L/L02/evaluation_config.json')
if cfg['evaluation'].get('dspy_enabled') is not False:fail('DSPy must remain excluded')
if not isinstance(eval_cfg['ready_for_final_run'],bool):fail('invalid execution gate flag')
if a.release:
 m=jsonfile(a.manifest)
 for x in m['replace_files']:
  p=ROOT/x['path']
  if not p.is_file():fail('release file missing: '+x['path']);continue
  b=p.read_bytes();git=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
  if git!=x['new_git_blob_sha1'] or hashlib.sha256(b).hexdigest()!=x['new_sha256']:fail('release hash mismatch: '+x['path'])
if errors:print('\n'.join(errors));sys.exit(1)
print(f'PASS: {len(tasks)} task rows; generated views match; {len(files)} local files inspected; {len(inventory)} repository paths resolved; known conflict and private filename checks passed.')
if a.inventory:print('PARTIAL COPY: missing unchanged remote contents were not scanned locally; inventory validates destinations only.')
print('Static checks only; actual API, permissions, semantic answer leakage, third-party URLs and candidate runtime require separate verification.')
