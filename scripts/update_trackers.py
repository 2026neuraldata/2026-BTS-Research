"""Build research task views from management/tasks.csv (stdlib only)."""
from pathlib import Path
import csv,json,collections,re,sys
from posixpath import relpath
from urllib.parse import urlsplit
R=Path(__file__).resolve().parents[1]
with (R/'management/tasks.csv').open(encoding='utf-8-sig') as f:tasks=list(csv.DictReader(f))
cfg=json.loads((R/'config.yaml').read_text(encoding='utf-8'))
detail_dir=cfg['tracking']['task_detail_dir']
team_path='docs/TEAM_TASKS.md'
if any(not re.fullmatch(r'[A-Z][0-9]+(?:-[0-9]+)?',t['id']) for t in tasks) or len({t['id'] for t in tasks})!=len(tasks):
 raise SystemExit('Invalid or duplicate task ID')
year=cfg['project']['year']; as_of=cfg['project']['as_of']; dates=cfg['dates']
def period(t):
 end=t.get('due') or t['end']
 return t['start'] if t['start']==end else t['start']+'–'+end
exceptions=dates.get('non_working_period_exceptions',{})
pauses=', '.join(period(x)+' '+x['reason'] for x in dates['non_working_periods'])
if exceptions:
 pauses += '. 휴식 기간과 겹치는 업무는 ' + ', '.join(
  f"{task_id} {period(window)}" for task_id,window in sorted(
   exceptions.items(),key=lambda item:tuple(map(int,item[1]['start'].split('/'))))) + '임'
def write_view(path, content):
 if '--check' in sys.argv:
  if not path.exists() or path.read_bytes()!=content.encode('utf-8'): raise SystemExit('OUTDATED: '+str(path))
 else:
  path.parent.mkdir(parents=True,exist_ok=True)
  path.write_bytes(content.encode('utf-8'))
colors={'H':'⚪','D':'🔵','E':'🟢','L':'🟣','C':'🟠','G':'🔴','P':'🟡'}
labels={'cancelled':'취소','planned':'미착수','in_progress':'진행 중','done':'완료','blocked':'진행 불가','conditional':'조건부','deferred':'보류','artifact_present':'산출물 확인','reported':'구현 보고','review':'검토 중'}
def detail_path(task_id,directory='.'):
 return relpath(f'{detail_dir}/{task_id}.md',directory)
task_ids={t['id'] for t in tasks}
def link_mentions(plain_text,directory='.'):
 def link(match):
  task_id=match[0]
  return f'[{task_id}]({detail_path(task_id,directory)})' if task_id in task_ids else task_id
 return re.sub(r'(?<![A-Za-z0-9_])[A-Z][0-9]+(?:-[0-9]+)?(?![A-Za-z0-9_])',link,plain_text)
def badge(task_id,directory='.'):
 return f"{colors[task_id[0]]} [**{task_id}**]({detail_path(task_id,directory)})"
def deps(t):
 return ', '.join(badge(x,detail_dir) for x in t['dependencies'].split(';') if x) or '없음'
def detail_links(value):
 # The source ledger's relative Markdown links are based in docs/.
 def rebase(match):
  url=urlsplit(match[1])
  if url.scheme or url.netloc or not url.path or url.path.startswith('/'):return match[0]
  path=relpath('docs/'+url.path,detail_dir)
  if url.path.endswith('/'):path+='/'
  return ']('+url._replace(path=path).geturl()+')'
 return re.sub(r'\]\(([^\s)]+)\)',rebase,value)
# A shared date specifies order of handoff, never a meeting or an hour slot.
order={task:i for i,task in enumerate(('C10','G07'))}
def key(t):return tuple(map(int,t['due'].split('/')))+(order.get(t['id'],0),t['id'])
# The owner column follows the ledger. Show the website reviewer in the handoff instructions.
web_tasks = {'C10', 'C11'}
with (R / cfg['demo']['checklist']).open(encoding='utf-8-sig') as f:
 web_reviewer = next(row['owner'] for row in csv.DictReader(f) if row['check_id']=='CHK-10')
def assignment(t):
 return t['owner'].replace(';','·')
def table(items):
 rows=['| 작업 ID | 해야 할 일 | 담당 | 기간 | 상태 |','|---|---|---|---|---|']
 for t in sorted(items,key=key):rows.append('| '+' | '.join([badge(t['id']),link_mentions(t['title']),assignment(t),period(t),labels[t['status']]])+' |')
 return '\n'.join(rows)
def team_table(items):
 from html import escape
 widths=[90,390,180,140,80]
 headers=['작업 ID','해야 할 일','담당','기간','상태']
 rows=['<table width="880">','<thead><tr>'+''.join(f'<th width="{w}">{h}</th>' for w,h in zip(widths,headers))+'</tr></thead>','<tbody>']
 for t in sorted(items,key=key):
  task_id=t['id']
  href=escape(detail_path(task_id,'docs'))
  link=f'{colors[task_id[0]]} <a href="{href}"><strong>{task_id}</strong></a>'
  cells=[link,escape(t['title']),escape(assignment(t)),escape(period(t)),escape(labels[t['status']])]
  rows.append('<tr>'+''.join(f'<td width="{w}">{v}</td>' for w,v in zip(widths,cells))+'</tr>')
 rows.extend(['</tbody>','</table>'])
 return '\n'.join(rows)
legend='🔵 D 데이터 · 🟢 E 에너지·탄소 · 🟣 L LLM 평가 · 🟠 C 앱 개발 · 🔴 G 전체 조율 · 🟡 P 포스터·발표 · ⚪ H 기존 성과'
active=[t for t in tasks if not t['id'].startswith('H')]
history=[t for t in tasks if t['id'].startswith('H')]
counts=collections.Counter(t['status'] for t in active)
summary=' · '.join(labels[k]+' '+str(v)+'개' for k,v in sorted(counts.items()) if v)
statusline='- 현재: '+summary+' (기존 성과 제외). 업무별 완료 기준은 각 작업 ID에서 확인함.'
event = cfg['final_event']
report = next(t for t in active if t['id'] == 'G05')
review = dates['written_review']
def event_summary(directory):
 def ref(task_id,title=None,resource=None):
  link=link_mentions(task_id,directory)
  return f'{link} [{title}]({resource})' if title else link
 def entry(task_id,show_owner=False,show_status=False):
  task=next(t for t in active if t['id']==task_id)
  owner = f" · {task['owner']}" if show_owner else ""
  status = f" · **{labels[task['status']]}**" if show_status else ""
  return f"**{period(task)}** {ref(task_id)} {task['title']}{owner}{status}"
 guide = relpath(event['guide_path'], directory)
 poster = relpath('deliverables/P/P03', directory)
 demo = relpath(cfg['demo']['guide_path'],directory)
 display = relpath(cfg['demo']['display']['guide'],directory)
 plan = relpath('deliverables/P/P04', directory)
 p04 = next(t for t in active if t['id']=='P04')
 preparation = relpath(cfg['demo']['preparation_record'],directory)
 prep = next(t for t in active if t['id']=='C09')
 revision = relpath(cfg['energy']['presentation_revision']['reference'],directory)
 energy = next(t for t in active if t['id']=='E05')
 app = next(t for t in active if t['id']=='C10')
 demo_check = next(t for t in active if t['id']=='G07')
 app_notes = relpath('deliverables/C/C10',directory)
 handoff = cfg['demo']['handoff']
 web, qr = handoff['website_url'], handoff['qr_original']
 url_status = '최종 주소 수령' if web['received'] else f"웹 반영 후 {web['planned_date']}까지 최종 주소 공유"
 qr_status = f"{qr['receipt_confirmed_on']} 수령 확인" if qr['received'] else '수령 미확인'
 confirmation = ' · '+event['g05_confirmed_on']+' 완료 확인' if report['status']=='done' else ' · '+labels[report['status']]
 return [
  f"- {entry('P02')} → {entry('P03')} · 공식 PPT 제출 기한 {dates['poster_submission']} · [{dates['poster_display']} 전시본]({poster}/).",
  f"- **{period(report)}** {ref('G05','최종결과보고서',guide)} · {report['owner']} · 공식 마감 {report['due']}{confirmation} · 기업 활용확인서 별도.",
  f"- **{period(energy)}** {ref('E05','INCOPA 2023 산정 기준 개정·검산·인계',revision)} · {energy['owner']} · {labels[energy['status']]}.",
  f"- {ref('C09','시연 서버·웹 기능·QR 준비',preparation)} · {prep['due']} {prep['owner']} {labels[prep['status']]}. QR 이미지 {qr_status}. {url_status}.",
  f"- {entry('P04')} · {p04['owner']} · **{labels[p04['status']]}** · [5분 발표·3분 질의응답]({plan}/README.md) · [웹 점검 전체 자료]({plan}/EVIDENCE.md) · [시연용 허재영·모니터 연결용 김선우 및 전원 지참물]({plan}/README.md#개인별-장비).",
  f"- {entry('G06',show_status=True)} · 김선우가 [전시할 내용과 표시 방식]({display})을 정하고 자료를 준비함.",
  f"- {entry('P05',show_status=True)} · 김선우가 5분 발표·3분 질의응답 대본과 12/29 개인별 지참 장비를 확정함.",
  f"- **{period(app)}** {ref('C10','INCOPA 2023 적용',app_notes+'/')} · {ref('C11')} LLM 오류 수정(기존 3건과 추가 2건) · **담당 {app['owner']}**. 웹사이트에 모두 반영하고 주소를 공유하면 {web_reviewer}가 최종 점검함. 별도 파일 제출 없음.",
  f"- **{period(demo_check)}** {ref('G07','노트북 시연·테이블용 QR 사진 인쇄본·백업 시험과 모니터 전시 자료 확정',demo)} · **{labels[demo_check['status']]}**. 웹·QR·영상은 {web_reviewer}가 최종 점검한 버전으로 확인함.",
  f"- {entry('P06')} · **매우 중요** · 전원이 연구 목적부터 결과의 근거와 한계까지 자기 말로 설명할 수 있도록 각자 AI와 [GitHub 자료](https://github.com/2026neuraldata/2026-BTS-Research)로 학습함. 제출·공유·완료 보고 없음.",
  f"- {entry('P07')} · 각자 본인이 가져갈 물품만 챙김. 모임·기기 시험·리허설 없음.",
  f"- {review['start']}–{review['end']} 서면평가 {event['written_points']}점 · {dates['presentation']} 현장평가 {event['onsite_points']}점.",
  f"- {entry('P08')} · {event['venue']} {event['booth']}번 부스 · 심사 {event['judging_group']}조 · 발표 {event['presentation_minutes']}분 · 질의응답 {event['qa_minutes']}분 · [공식 등록·심사 시각]({guide}).",
 ]
text=[
 '# 연구 진행 현황','',
 '[전체 실행 업무](#전체-실행-업무) · [기존 성과](#기존-성과) · [담당별 작업과 제출물](docs/TEAM_TASKS.md)','',
 '표에서 **작업 ID**를 누르면 해당 작업의 상세 페이지가 열림.','',
 f'- 기준일: {as_of}. 연도: {year}.',statusline,*event_summary('.'),'- 휴식 기간 · '+link_mentions(pauses)+'.','',legend,'',
 '## 전체 실행 업무','',
 '완료 기준은 작업별 상세 페이지에서 확인함. 평가용 모델 실행 조건은 평가 규격을 따름.','',
 table(active),'','## 기존 성과','',table(history),'',
 '[담당별 상세 작업](docs/TEAM_TASKS.md) · [전체 일정](docs/ROADMAP.md) · [LLM 평가 설계](docs/EVALUATION_PROTOCOL.md)'
]
write_view(R/'PROGRESS.md','\n'.join(text)+'\n')
by_owner=collections.defaultdict(list)
for t in active:
 for name in t['owner'].split(';'):by_owner[name].append(t)
owners=[name for name in dict.fromkeys(['김선우','임수현','이건희','허재영','전원','팀 공통',*by_owner]) if name in by_owner]
def anchor(name):return name.replace(' ','-')
navigation=[' · '.join(f'[{name}](#{anchor(name)})' for name in owners),'',
           '표에서 **작업 ID**를 누르면 해당 작업의 실행 순서, 제출물, 완료 기준을 확인할 수 있음.','']
team=['# 담당별 작업과 제출물','',*navigation,*event_summary('docs'),'',f'- {year}년 월/일 기준임. 개인별 작업 시각을 지정하지 않음.','- 휴식 기간 · '+link_mentions(pauses,'docs')+'.',"- **공통 제출 규칙:** 제출물이 있는 경우 해당 업무 기간 내 BTS 카카오톡 단체방에 공유함. [C10](tasks/C10.md)·[C11](tasks/C11.md)은 허재영이 반영한 사이트 주소만 김선우에게 공유함. [전원](#전원) 업무인 [P06](tasks/P06.md) 개인 학습과 [P07](tasks/P07.md) 지참물 점검은 김선우·임수현·이건희·허재영이 각자 진행함. 두 업무 모두 제출·공유·완료 보고가 없음.","- **제출 형식 준수:** 각 업무에 명시된 제출 파일 형식(CSV, JSON, PDF, MD 등) 및 필수 제출물 구성을 반드시 준수해야 함.","- **진행 관리 규칙:** 김선우가 제출 대상 업무의 산출물과 진행 상황을 검토하고, 허재영이 GitHub 저장소와 전체 일정을 관리함.","- **업무 의존성 유지:** 특정 팀원의 결과물이 후속 업무에 필요한 경우 기존 선행 작업 및 인계 관계를 유지함.","- **제출 대상자:** 모든 팀원이 연구 이해 및 설계 검토를 위해 자료를 열람할 수 있음.",f"- **{as_of} 상태 기준:** {summary}. 완료 및 조건부의 의미는 각 업무의 완료 기준을 따름. 최종 평가 실행 승인 조건은 평가 규격 참조. 개인 학습에 대한 확인 기록은 수집하지 않음.","- **비공개 자료 보호:** 평가자료는 연구 이해 및 평가 설계 검토 목적으로 팀원이 자유롭게 열람할 수 있으나, 최종 평가문항 및 정답자료를 평가 대상 LLM의 개발·최적화·성능 개선에 사용하지 않음. 공개 GitHub·후보 LLM/RAG에 비공개 자료 입력 금지. C05 실행은 승인된 보정/검증 자료만 사용. [공유 주의사항](TEAM_SHARING_POLICY.md) 및 [평가 접근 통제](EVALUATION_ACCESS_CONTROL.md) 준수. API 키 미포함.","","**공식 제출** · G05 세부 접수 기록은 팀 내부에만 보관함.","",legend,'']
for name in owners:
 team += ['## '+name,'']
 if name==web_reviewer:
  team += [f"**{next(t['due'] for t in active if t['id']=='C10')}까지 웹사이트 최종 점검**　허재영이 [C10](tasks/C10.md)과 [C11 다섯 항목](tasks/C11.md)을 모두 반영하고 주소를 공유하면 {web_reviewer}가 해당 웹사이트를 점검함. 이상이 없으면 두 작업을 마침.",'']
 team += [team_table(by_owner[name]),'']
write_view(R/team_path,'\n'.join(team))

index=relpath(team_path,detail_dir)
progress=relpath('PROGRESS.md',detail_dir)
for t in sorted(tasks,key=key):
 task_id=t['id']
 historical=task_id.startswith('H')
 if historical:
  back=[f'[연구 진행 현황 · 기존 성과]({progress}#기존-성과)',f'[전체 실행 업무]({progress}#전체-실행-업무)']
 else:
  back=[f'[{name} 작업표]({index}#{anchor(name)})' for name in t['owner'].split(';')]
  if task_id in web_tasks:
   back.append(f'[{web_reviewer} 최종 점검]({index}#{anchor(web_reviewer)})')
  back.extend([f'[담당별 작업과 제출물]({index})',f'[연구 진행 현황]({progress}#전체-실행-업무)'])
 detail=[
  f"# {colors[task_id[0]]} {task_id} · {t['title']}",'',
  '← '+' · '.join(back),'',
  '| 담당 | 기록 기간 | 당시 상태 |' if historical else '| 담당 | 기간 | 상태 |','|---|---|---|',
  f"| {assignment(t)} | {period(t)} | {labels[t['status']]} |",'',
 ]
 if task_id=='G07' and cfg['demo']['handoff']['qr_original']['received']:
  qr=cfg['demo']['handoff']['qr_original']
  receipt=f"{qr['shared_by']} 공유본({qr['image_format']} · {qr['width_px']} × {qr['height_px']} px)"
  match=qr.get('matches_test_url_from')
  note=f"{receipt}의 연결 주소가 {match} 웹 점검 주소와 일치함." if match else receipt
  detail += [f"> **{qr['receipt_confirmed_on']} QR 이미지 수령 확인**　{note} C10·C11 반영 후 최종 주소 대조와 사진 인쇄본 접속 시험을 별도로 진행함.",'']
 if historical:
  detail += [
   f"> 기록 당시의 성과임. 이후 업무와 일정은 [현재 작업표]({index})에서 확인할 수 있음.",'',
   '## 산출물','',detail_links(t['deliverables']),'',
   '## 당시 확인 내용','',link_mentions(t['acceptance'],detail_dir).rstrip('.')+'.',''
  ]
 else:
  steps=[f'{i}. {detail_links(step)}.' for i,step in enumerate(t['steps'].split('|'),1)]
  if task_id=='C11':
   instructions=['## 추가 수정 2건 · 허재영 웹 반영','',*steps[3:],'',
                 '## 기존 3건 · 웹 반영 후 김선우 재확인','',*steps[:3]]
  else:
   instructions=['## 실행 순서','',*steps]
  detail += [
   f"- **목적** {detail_links(t['purpose'])}",
   f"- **먼저 필요한 작업** {deps(t)}",
   f"- **준비 자료** {detail_links(t['inputs'] or '관련 원문과 현황 보고서')}.",'',
   *instructions,'',
   '## 웹사이트 공유' if task_id in web_tasks else '## 제출물','',detail_links(t['deliverables'])+'.','',
   '## 완료 기준','',detail_links(t['acceptance']).rstrip('.')+'.',''
  ]
 write_view(R/detail_dir/f'{task_id}.md','\n'.join(detail))
print(f'Task detail pages: {len(active)} active, {len(history)} historical')

