"""Validate the research plan's dates, dependency graph, and source coverage."""
from pathlib import Path
from datetime import datetime
import csv,json,sys,re

ROOT=Path(__file__).resolve().parents[1]
def read_csv(p):
    with (ROOT/p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
tasks=read_csv('management/tasks.csv'); by_id={t['id']:t for t in tasks}
cfg=json.loads((ROOT/'config.yaml').read_text(encoding='utf-8'))
errors=[]
def parse_date(s):return datetime.strptime('2026/'+s,'%Y/%m/%d').date()
if len(by_id)!=len(tasks):errors.append('Duplicate task ID')
pauses=[(parse_date(x['start']),parse_date(x['end']),x['reason']) for x in cfg['dates']['non_working_periods']]
statuses={'cancelled','planned','in_progress','review','done','blocked','conditional','deferred','artifact_present','reported'}
for t in tasks:
    try: start,end=map(parse_date,[t['start'],t['due']])
    except ValueError: errors.append(f"{t['id']}: invalid date");continue
    if start>end:errors.append(f"{t['id']}: reversed dates")
    exception=cfg['dates'].get('non_working_period_exceptions',{}).get(t['id'])
    within_exception=exception and parse_date(exception['start'])<=start<=end<=parse_date(exception['end'])
    # A completion report is a dated record, not a new work assignment.
    reported=cfg['dates'].get('completion_report_dates',{}).get(t['id'])
    record_only=reported and t['status']=='done' and t['start']==t['due']==reported
    if reported and not record_only:errors.append(f"{t['id']}: inconsistent completion report")
    for pause0,pause1,reason in pauses:
        if start<=pause1 and end>=pause0 and not within_exception and not record_only:errors.append(f"{t['id']}: overlaps non-working period ({reason})")
    if t['status'] not in statuses:errors.append(f"{t['id']}: unknown status")
    for k in ['owner','deliverables','acceptance','basis']:
        if not t[k].strip():errors.append(f"{t['id']}: missing {k}")
    for dep in filter(None,t['dependencies'].split(';')):
        if dep not in by_id:errors.append(f"{t['id']}: unknown dependency {dep}")
        elif t['status']!='cancelled' and by_id[dep]['status']=='cancelled':errors.append(f"{t['id']}: active task depends on cancelled task {dep}")
        elif parse_date(by_id[dep]['due'])>parse_date(t['due']):errors.append(f"{t['id']}: dependency due after dependent")
# Cancelled meeting is retained as history, never a completed meeting.
if by_id.get('G03',{}).get('status')!='cancelled':errors.append('G03 must remain cancelled')
if by_id.get('G03',{}).get('dependencies')!='G02':errors.append('G03 history dependency must be G02 only')
if '11/29' in cfg['dates']['meeting_days']:errors.append('Cancelled meeting remains in meeting_days')
seen=set();active=set()
def visit(id):
    if id in active:errors.append('Dependency cycle: '+id);return
    if id in seen:return
    active.add(id)
    for dep in filter(None,by_id[id]['dependencies'].split(';')):
        if dep in by_id:visit(dep)
    active.remove(id);seen.add(id)
for id in by_id:visit(id)
manifest=read_csv('management/source_manifest.csv')
drive=[x for x in manifest if x['item_type']=='Drive file']
extras=[x for x in manifest if x['item_type']=='ZIP-only file']
if len(drive)!=289 or len(extras)!=4:errors.append('Source coverage differs from 289 Drive + 4 ZIP-only files')
if len({x['drive_file_id'] for x in drive})!=289:errors.append('Duplicate Drive source ID')
if len({x['sha256'] for x in drive})!=253:errors.append('Distinct-byte count differs from 253')
for x in manifest:
    if not re.fullmatch(r'[a-f0-9]{64}',x['sha256']):errors.append('Invalid source hash: '+x['audit_id'])
# Dates govern the workload. Only the organizer's timetable has fixed hours.
event=cfg['final_event']
if sum(event['onsite_rubric'].values())!=event['onsite_points']:
    errors.append('Onsite points do not sum to the published total')
if 'task_hours' in event or 'p06_team_start' in event or 'verification_only' in cfg['dates']:
    errors.append('Remove obsolete time slots and single-day review settings')
freeze=cfg['dates']['materials_freeze']
event_day=cfg['dates']['presentation']
if (freeze,event_day)!=('12/27','12/29'):
    errors.append('Check materials freeze and event dates')
expected_windows={'P02':('12/11','12/11'),'P03':('12/12','12/17'),'G05':('12/17','12/20'),
                  'P04':('12/24','12/24'),'G06':('12/24','12/25'),'P05':('12/24','12/25'),'P06':('12/26','12/28'),
                  'P07':('12/28','12/28'),'P08':(event_day,event_day)}
expected_windows.update({k:('12/23','12/23') for k in ('E05','C09')})
web_tasks=('C10','C11')
web_handoff=cfg['demo']['handoff']['website_url']
web_due=web_handoff['planned_date']
if web_due!='12/27' or tuple(web_handoff.get('required_tasks',[]))!=web_tasks:
    errors.append('Check the C10/C11 final website handoff and deadline')
expected_windows.update({k:('12/24',web_due) for k in web_tasks})
expected_windows['G07']=('12/26',freeze)
holiday_tasks=('P04','G06','P05')+web_tasks
for task in ('P02','P03','G05')+holiday_tasks:
    window=cfg['dates']['non_working_period_exceptions'].get(task,{})
    if (window.get('start'),window.get('end'))!=expected_windows[task]:
        errors.append(task+': inconsistent non-working period exception')
if cfg['dates']['poster_final']!=by_id['P03']['due'] or cfg['dates']['poster_display']!=by_id['P03']['due']:
    errors.append('P03: exhibition version and task end must agree')
if cfg['dates']['poster_submission']!='12/13' or event['g05_confirmed_on']!='12/23':
    errors.append('Keep the organizer deadline and the report confirmation separate')
for task,(first,last) in expected_windows.items():
    row=by_id.get(task,{})
    if (row.get('start'),row.get('due'))!=(first,last):
        errors.append(f'{task}: wrong date range')
    if re.search(r'\b[0-2]?\d:[0-5]\d', ' '.join(row.values())):
        errors.append(f'{task}: personal time slot in task ledger')
for row in tasks:
    if row['status']=='cancelled':continue
    deadline=web_due if row['id'] in web_tasks else freeze
    if row['id'] not in ('P06','P07','P08') and parse_date(row['due'])>parse_date(deadline):
        errors.append(row['id']+': preparation after deadline')
    if row['id'] not in holiday_tasks and parse_date(row['start'])<=parse_date('12/25') and parse_date(row['due'])>=parse_date('12/24'):
        errors.append(row['id']+': unexpected holiday work')
milestones=read_csv('management/milestones.csv')
for row in milestones:
    if row['date']=='12/28' and not row['title'].startswith(('P06 ','P07 ')):
        errors.append('Only individual study and packing on 12/28')
    if row['date'] in ('12/23','12/24','12/25','12/26','12/27','12/28') and re.search(r'\d+:\d+',row['title']):
        errors.append('Personal time slot in milestones')
    task=row['title'].split()[0]
    if task in web_tasks+('G07',) and row['owner']!=by_id.get(task,{}).get('owner'):
        errors.append(task+': milestone owner must match the task owner')
    if task in expected_windows and not (task=='C09' and row['title'].startswith('C09 자료 전달 안내')):
        first,last=expected_windows[task]
        if not parse_date(first)<=parse_date(row['date'])<=parse_date(last):
            errors.append(task+': milestone outside task window')
presentation={'P05':'발표대본·장비 확정','P06':'전원 연구 흐름 숙지',
              'P07':'개인별 지참물 점검','P08':'최종 성과 발표회'}
for key,title in presentation.items():
    if by_id.get(key,{}).get('title')!=title:errors.append(key+': presentation task title mismatch')
    if key!='P05' and by_id.get(key,{}).get('owner')!='전원':errors.append(key+': owner must be 전원')
for task in ('P06','P07'):
    row=by_id.get(task,{})
    if any(m['owner']!='전원' for m in milestones if m['title'].startswith(task+' ')):
        errors.append(task+': milestone owner must be 전원')
    if not row.get('deliverables','').startswith('없음'):
        errors.append(task+': individual task requires no submission')
for task in ('P02','P03','G05','P04','G06','P05','G07','P06','P07','P08')+web_tasks:
    dates_logged={m['date'] for m in milestones if m['title'].startswith(task+' ')}
    if not set(expected_windows[task]).issubset(dates_logged):errors.append(task+': missing task milestone')
if by_id.get('P06',{}).get('deliverables')!='없음' or any('P06' in t['dependencies'].split(';') for t in tasks):
    errors.append('P06 must remain independent, with no handoff or deliverable')
if by_id.get('G06',{}).get('title')!='모니터 전시 자료 구성' or by_id.get('G07',{}).get('owner')!='전원':
    errors.append('Check G06 display preparation and G07 team review')
for task in ('P02','P03','G05','G06','P04','P05'):
    if by_id.get(task,{}).get('owner')!='김선우':errors.append(task+': sole owner must be 김선우')
for task,dep in [('C10','E05'),('C10','C09'),('G06','D02'),('G06','P03'),('G06','P04'),('G07','G06'),('G07','C09'),('G07','P05'),('P05','P04'),('P07','P05'),('P08','P05'),('P08','P07'),('P08','G07')]:
    if dep not in by_id.get(task,{}).get('dependencies','').split(';'):errors.append(f'{task}: missing handoff {dep}')
development=[t['id'] for t in tasks if t['id'].startswith('C') and t['owner']=='허재영']
if len(development)<11 or development != [f'C{i:02}' for i in range(1,len(development)+1)]:
    errors.append('Development tasks must appear in C01–C11 order')
for task,dep in [('C07','D04'),('C08','C07'),('C09','C08')]:
    if dep not in by_id.get(task,{}).get('dependencies','').split(';'):
        errors.append(f'{task}: missing dependency {dep}')
if cfg['dates']['completion_report_dates'].get('C09')!=by_id.get('C09',{}).get('due'):
    errors.append('The demo preparation report belongs to C09')
demo=cfg['demo']
if (demo.get('computer_type'), demo.get('computer_count'), demo.get('computer_required'))!=('laptop', 2, True):
    errors.append('P04 requires separate laptops for the demo and the display')
laptops = demo.get('laptops', {})
for role, owner in [('demo', '허재영'), ('display', '김선우')]:
    laptop = laptops.get(role, {})
    if laptop.get('owner') != owner or laptop.get('charger') is not True:
        errors.append(f'P04: {owner} must bring the {role} laptop and its charger')
if laptops.get('display', {}).get('adapter') != 'HDMI':
    errors.append('P04: the display laptop needs an HDMI adapter')
if sorted(demo.get('phone_carriers', [])) != sorted(['김선우', '허재영', '임수현', '이건희']):
    errors.append('P04: all four team members must bring their phones')
display=demo['display']
if (display.get('materials_task'),display.get('approval_task'),display.get('onsite_setup_task'))!=('G06','G07','P08'):
    errors.append('Prepare in G06, finalize in G07 and connect on site in P08')
qr=demo.get('qr_distribution',{})
if (qr.get('medium'),qr.get('placement'),qr.get('verification_task'))!=('photo_print','booth_table','G07'):
    errors.append('G07 must check the photo print used on the booth table')
for key in ('guide','template'):
    if not (ROOT/display[key]).is_file():
        errors.append(f'Missing display {key}')
checks=read_csv(demo['checklist'])
if not checks or len({x['check_id'] for x in checks})!=len(checks):errors.append('Missing or duplicate demo check IDs')
for row in checks:
    if row['task'] not in by_id or not all(row.get(k) for k in ('check_id','owner','action','expected')):
        errors.append('Incomplete demo test case: '+str(row.get('check_id')))
    if row['status']!='NOT_RUN' or any(row[k] for k in ('actual','evidence_ref','device_network')):
        errors.append('Use a private copy for real demo results')
if any(row['owner']!='김선우' for row in checks if row['task']=='C10'):
    errors.append('C10/C11: Kim Seonwoo performs the final website checks after deployment')
if demo['preparation_record']!='deliverables/C/C09/README.md':
    errors.append('Wrong C09 preparation record')
if (demo.get('preparation_task'),demo.get('verification_task'))!=('G07','G07'):
    errors.append('Incorrect preparation or review task')
expected_checks={f'CHK-{i:02}':task for task,first,last in
                 [('C10',1,10),('G07',11,20),('P08',21,23)]
                 for i in range(first,last+1)}
expected_checks.update({'CHK-09A':'C10','CHK-12A':'G07','CHK-18A':'G07','CHK-18B':'G07','CHK-18C':'G07','CHK-19A':'G07','CHK-21A':'P08'})
if {r['check_id']:r['task'] for r in checks}!=expected_checks:
    errors.append('Demo check assigned to the wrong stage')
if by_id.get('C09',{}).get('status')=='done' and not (ROOT/demo['preparation_record']).is_file():
    errors.append('C09: missing preparation record')
# G07 can test equipment and finalize exhibition materials before the web handoff.
# Each confirmed online route or recording still requires both completed web tasks.
routes=set(demo.get('reviewed_routes',[]))
if routes & {'laptop','qr','concurrent','video'}:
    for task in web_tasks:
        if by_id.get(task,{}).get('status')!='done':
            errors.append(f'G07: {task} website check incomplete for app or recording')
if by_id.get('G07',{}).get('status')=='done':
    # A verified fallback does not certify an unavailable live channel.
    required={'laptop':['pc_verified'],'qr':['public_url_verified','printed_qr_verified'],'concurrent':['pc_verified','public_url_verified','printed_qr_verified','simultaneous_access_verified'],'video':['backup_verified'],'offline':[],'print':[]}
    if not routes or routes-set(required):errors.append('G07: identify the reviewed routes')
    for route in routes & set(required):
        for flag in required[route]:
            if demo.get(flag) is not True:errors.append(f'G07: missing {flag}')
if by_id.get('C10',{}).get('status')=='done' and by_id.get('E05',{}).get('status')!='done':
    errors.append('C10: E05 handoff incomplete')
if errors:
    print('\n'.join(errors));sys.exit(1)
print(f'PASS: {len(tasks)} tasks; acyclic dependencies; handoffs, pauses, freeze and individual tasks validated; 289 Drive + 4 ZIP-only source records.')
