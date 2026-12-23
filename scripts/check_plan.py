"""Validate the research plan's dates, dependency graph, and source coverage."""
from pathlib import Path
from datetime import datetime,timedelta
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
# The ledger supplies work dates. Event settings define the cutoff and timed handoffs.
event=cfg['final_event']
if sum(event['onsite_rubric'].values())!=event['onsite_points']:
    errors.append('Onsite points do not sum to the published total')
hours=event['task_hours']
slots={}
# E05 has a calendar deadline only. The remaining event tasks have timed handoffs.
for task in ('C10','P04','P05','G06','P06'):
    try:
        row=by_id[task]
        start,end=(datetime.strptime(t,'%H:%M').time() for t in hours[task])
        if row['start']!=row['due'] or start>=end:errors.append(f'{task}: invalid time slot')
        slots[task]=(parse_date(row['due']),start,end)
    except (KeyError,ValueError):
        errors.append(f'{task}: missing task or invalid hours')
# Lock the schedule to the event. Final checks must never become a production day.
freeze=parse_date(cfg['dates']['materials_freeze'])
audit=parse_date(cfg['dates']['verification_only'])
event_day=parse_date(cfg['dates']['presentation'])
if audit!=freeze+timedelta(days=1) or event_day!=audit+timedelta(days=1):
    errors.append('Freeze, review and event must be consecutive')
for t in tasks:
    if t['status']=='cancelled':continue
    if t['id'] in ('P06','P07'):
        expected=audit if t['id']=='P06' else event_day
        if parse_date(t['start'])!=expected or parse_date(t['due'])!=expected:
            errors.append(f"{t['id']}: wrong review/event date")
    elif parse_date(t['due'])>freeze:
        errors.append(f"{t['id']}: work after freeze")
if 'G06' in slots and slots['G06'][0]!=freeze:
    errors.append('G06 must close preparation on the freeze date')
if 'C10' in slots and slots['C10'][0]>=freeze:
    errors.append('C10 must finish before the final preparation day')
for row in read_csv('management/milestones.csv'):
    if parse_date(row['date'])==audit and set(re.findall(r'\b[A-Z]\d{2}\b',row['title']))!={'P06'}:
        errors.append('Only P06 milestones allowed on review day')
if 'P06' in slots:
    _,begin,end=slots['P06']
    if not begin<datetime.strptime(event['p06_team_start'],'%H:%M').time()<end:
        errors.append('P06: invalid team start time')
for task,(day,start,end) in slots.items():
    for dep in by_id[task]['dependencies'].split(';'):
        if dep in slots and day==slots[dep][0] and start<slots[dep][2]:
            errors.append(f'{task}: starts before handoff from {dep}')
    for other,(day2,start2,end2) in slots.items():
        if task>=other or day!=day2 or max(start,start2)>=min(end,end2):continue
        owners=set(by_id[task]['owner'].split(';'))
        others=set(by_id[other]['owner'].split(';'))
        if owners & others or '전원' in (owners | others):errors.append(f'{task}/{other}: overlapping owners')
for task,dep in [('C10','E05'),('C10','C09'),('G06','C10'),('G06','C09'),('G06','P04'),('G06','P05'),('P06','G06'),('P07','P06')]:
    if dep not in by_id.get(task,{}).get('dependencies','').split(';'):errors.append(f'{task}: missing handoff {dep}')
development=[t['id'] for t in tasks if t['id'].startswith('C') and t['owner']=='허재영']
if len(development)<10 or development != [f'C{i:02}' for i in range(1,len(development)+1)]:
    errors.append('Development tasks must appear in C01–C10 order')
for task,dep in [('C07','D04'),('C08','C07'),('C09','C08')]:
    if dep not in by_id.get(task,{}).get('dependencies','').split(';'):
        errors.append(f'{task}: missing dependency {dep}')
if cfg['dates']['completion_report_dates'].get('C09')!=by_id.get('C09',{}).get('due'):
    errors.append('The demo preparation report belongs to C09')
demo=cfg['demo']
if (demo.get('computer_type'), demo.get('computer_count'), demo.get('computer_required'))!=('laptop', 1, True):
    errors.append('Use one laptop for the booth demo')
display=demo['display']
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
if demo['preparation_record']!='deliverables/C/C09/README.md':
    errors.append('Wrong C09 preparation record')
if (demo.get('preparation_task'),demo.get('verification_task'))!=('G06','P06'):
    errors.append('Incorrect preparation or review task')
expected_checks={f'CHK-{i:02}':task for task,first,last in
                 [('C10',1,10),('G06',11,18),('P06',19,20),('P07',21,23)]
                 for i in range(first,last+1)}
expected_checks.update({'CHK-18A':'G06','CHK-18B':'G06','CHK-18C':'G06','CHK-19A':'P06','CHK-21A':'P07'})
if {r['check_id']:r['task'] for r in checks}!=expected_checks:
    errors.append('Demo check assigned to the wrong stage')
if by_id.get('C09',{}).get('status')=='done' and not (ROOT/demo['preparation_record']).is_file():
    errors.append('C09: missing preparation record')
if by_id.get('P06',{}).get('status')=='done':
    if by_id.get('G06',{}).get('status')!='done':errors.append('P06: missing frozen materials')
    for flag in ('public_url_verified','pc_verified','simultaneous_access_verified','backup_verified'):
        if demo.get(flag) is not True:errors.append(f'P06: missing {flag}')
    if by_id.get('C10',{}).get('status')!='done':errors.append('P06: missing approved C10 build')
if by_id.get('C10',{}).get('status')=='done' and by_id.get('E05',{}).get('status')!='done':
    errors.append('C10: missing E05 sign-off')
if errors:
    print('\n'.join(errors));sys.exit(1)
print(f'PASS: {len(tasks)} tasks; acyclic dependencies; handoffs, pauses, freeze and review day checked; 289 Drive + 4 ZIP-only source records.')
