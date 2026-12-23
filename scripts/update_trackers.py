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
if any(not re.fullmatch(r'[A-Z][0-9]+',t['id']) for t in tasks) or len({t['id'] for t in tasks})!=len(tasks):
 raise SystemExit('Invalid or duplicate task ID')
year=cfg['project']['year']; as_of=cfg['project']['as_of']; dates=cfg['dates']
pauses=', '.join(x['start']+'–'+x['end']+' '+x['reason'] for x in dates['non_working_periods'])
exceptions=dates.get('non_working_period_exceptions',{})
if exceptions:
 pauses += ' (' + ', '.join(f"{task_id} {window['start']}–{window['end']}" for task_id,window in sorted(exceptions.items())) + ' 예외)'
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
 return re.sub(r'(?<![A-Za-z0-9_])[A-Z][0-9]+(?![A-Za-z0-9_])',link,plain_text)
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
hours=cfg['final_event']['task_hours']
def period(t):
 datestr=t['start'] if t['start']==t['due'] else t['start']+'–'+t['due']
 if dates.get('completion_report_dates',{}).get(t['id'])==t['due'] and t['status']=='done':
  return datestr+' 보고'
 window=hours.get(t['id'])
 if t['id']=='P06' and window:
  team_start=cfg['final_event']['p06_team_start']
  return f"{datestr} {window[0]}–{team_start} 허재영 · {team_start}–{window[1]} 전원"
 return datestr + (' ' + '–'.join(window) if window else '')
def key(t):return tuple(map(int,t['due'].split('/')))+(hours.get(t['id'],[''])[0],t['id'])
def table(items):
 rows=['| 작업 ID | 해야 할 일 | 담당 | 기간 | 상태 |','|---|---|---|---|---|']
 for t in sorted(items,key=key):rows.append('| '+' | '.join([badge(t['id']),link_mentions(t['title']),t['owner'].replace(';','·'),period(t),labels[t['status']]])+' |')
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
  cells=[link,escape(t['title']),escape(t['owner'].replace(';','·')),escape(period(t)),escape(labels[t['status']])]
  rows.append('<tr>'+''.join(f'<td width="{w}">{v}</td>' for w,v in zip(widths,cells))+'</tr>')
 rows.extend(['</tbody>','</table>'])
 return '\n'.join(rows)
legend='🔵 D 데이터 · 🟢 E 에너지·탄소 · 🟣 L LLM 평가 · 🟠 C 앱 개발 · 🔴 G 전체 조율 · 🟡 P 포스터·발표 · ⚪ H 기존 성과'
active=[t for t in tasks if not t['id'].startswith('H')]
history=[t for t in tasks if t['id'].startswith('H')]
counts=collections.Counter(t['status'] for t in active)
summary=' · '.join(labels[k]+' '+str(v)+'개' for k,v in sorted(counts.items()) if v)
statusline='- 현재: '+summary+' (기존 성과 제외). 실행 승인 조건은 평가 규격 및 업무별 완료 기준 참조.'
event = cfg['final_event']
report = next(t for t in active if t['id'] == 'G05')
review = dates['written_review']
def event_summary(directory):
 # In the progress summary, let the ID open the task and the title open the resource.
 def ref(task_id,title=None,resource=None):
  if directory=='.':
   link=link_mentions(task_id)
   return f'{link} [{title}]({resource})' if title else link
  return f'[{task_id} {title}]({resource})' if title else task_id
 guide = relpath(event['guide_path'], directory)
 poster = relpath('deliverables/P/P03', directory)
 demo = relpath(cfg['demo']['guide_path'],directory)
 display = relpath(cfg['demo']['display']['guide'],directory)
 preparation = relpath(cfg['demo']['preparation_record'],directory)
 prep = next(t for t in active if t['id']=='C09')
 revision = relpath(cfg['energy']['presentation_revision']['reference'],directory)
 energy = next(t for t in active if t['id']=='E05')
 app = next(t for t in active if t['id']=='C10')
 app_notes = relpath('deliverables/C/C10',directory)
 freeze = dates['materials_freeze']
 audit = dates['verification_only']
 handoff = cfg['demo']['handoff']
 web, qr = handoff['website_url'], handoff['qr_original']
 url_status = '수령' if web['received'] else web['planned_date']+' 전달 예정'
 qr_status = '수령' if qr['received'] else qr['expected_date']+' 수령 예상(미확정)'
 confirmation = ' · '+event['g05_confirmed_on']+' 완료 확인' if report['status']=='done' else ' · '+labels[report['status']]
 return [
  f"- {ref('G05','최종결과보고서',guide)} · {report['owner']}{confirmation} · 공식 마감 {report['due']} {event['report_deadline_time']} · 기업 활용확인서 별도.",
  f"- **{energy['due']} 마감** · {ref('E05','INCOPA 2023 산정 기준 개정·검산·인계',revision)} · {energy['owner']} · {labels[energy['status']]}.",
  f"- {ref('C09','시연 서버·웹 기능·QR 준비',preparation)} · {prep['due']} {prep['owner']} {labels[prep['status']]} 보고. 최종 웹사이트 주소 {url_status}, QR 원본 {qr_status}.",
  f"- **{app['due']} {hours['C10'][0]}–{hours['C10'][1]}** {ref('C10','허재영 앱 반영·김선우 검수·배포',app_notes+'/')}. 오후 {ref('P04')} 대본·{ref('P05')} 문답 작성.",
  f"- [67번 부스 전시]({display}) · 노트북 1대에서 LLM 시연. HDMI 연결 모니터는 관람 중 30초 반복, 심사 중 결과 비교표 고정. QR은 검증한 경로만 사용함.",
  f"- **{freeze} {hours['G06'][1]}까지** {ref('G06','사전 시험·오류 조치 및 자료 확정',demo)}. 모니터 화면·백업 영상·인쇄 QR·보고서·대본·문답 확정 기한.",
  f"- **{audit} {ref('P06')} 점검 전용** · {hours['P06'][0]}부터 허재영 기기 확인, {event['p06_team_start']}부터 전원 발표 시간 확인. 수정·재배포·자료 제작 금지.",
  f"- {review['start']}–{review['end']} 서면평가 {event['written_points']}점 · {dates['presentation']} 현장평가 {event['onsite_points']}점.",
  f"- **{dates['presentation']} {event['judging_time']}** {event['venue']} · 심사 {event['judging_group']}조 · {event['booth']}번 부스 · 발표 {event['presentation_minutes']}분 · 질의응답 {event['qa_minutes']}분.",
  f"- {event['team']} 참석자 등록 {event['registration']['start']}–{event['registration']['end']} · 팀장 참석 필수, 팀원 전원 참석 권장.",
  f"- 포스터 제작 기한 {dates['poster_final']} · 공식 제출 기한 {dates['poster_submission']} · [{dates['poster_display']} 전시본]({poster}/).",
 ]
text=[
 '# 연구 진행 현황','',
 '[전체 실행 업무](#전체-실행-업무) · [기존 성과](#기존-성과) · [담당별 작업과 제출물](docs/TEAM_TASKS.md)','',
 '표에서 **작업 ID**를 누르면 해당 작업의 상세 페이지가 열림.','',
 f'- 기준일: {as_of}. 연도: {year}.',statusline,*event_summary('.'),'- 업무 배정 제외: '+link_mentions(pauses)+'.','',legend,'',
 '## 전체 실행 업무','',
 '완료는 해당 업무의 완료 기준 충족을 뜻하며 후속 실행 승인과 별개임. 조건부 업무의 상세 조건은 업무 원장 참조.','',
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
team=['# 담당별 작업과 제출물','',*navigation,*event_summary('docs'),'',f'- {year}년 월/일 기준임. 시각은 한국 시간으로 표시함.','- 업무 배정 제외: '+pauses+'.',"- **공통 제출 규칙:** 모든 산출물(비공개 평가자료 포함)은 해당 업무 기간 내 BTS 카카오톡 단체방에 공유함.","- **제출 형식 준수:** 각 업무에 명시된 제출 파일 형식(CSV, JSON, PDF, MD 등) 및 필수 제출물 구성을 반드시 준수해야 함.","- **진행 관리 규칙:** 김선우가 제출물의 형식 준수 여부와 연구 진행 상황을 검토하고, 허재영이 GitHub 저장소와 전체 일정을 관리함.","- **업무 의존성 유지:** 특정 팀원의 결과물이 후속 업무에 필요한 경우 기존 선행 작업 및 인계 관계를 유지함.","- **제출 대상자:** 모든 팀원이 연구 이해 및 설계 검토를 위해 자료를 열람할 수 있음.",f"- **{as_of} 상태 기준:** {summary}. 완료 및 조건부의 의미는 각 업무의 완료 기준을 따름. 최종 평가 실행 승인 조건은 평가 규격 참조. 회의 및 독립 업무는 예정대로 진행하고 미완료는 기록함.","- **비공개 자료 보호:** 평가자료는 연구 이해 및 평가 설계 검토 목적으로 팀원이 자유롭게 열람할 수 있으나, 최종 평가문항 및 정답자료를 평가 대상 LLM의 개발·최적화·성능 개선에 사용하지 않음. 공개 GitHub·후보 LLM/RAG에 비공개 자료 입력 금지. C05 실행은 승인된 보정/검증 자료만 사용. [공유 주의사항](TEAM_SHARING_POLICY.md) 및 [평가 접근 통제](EVALUATION_ACCESS_CONTROL.md) 준수. API 키 미포함.","","**공식 제출** · G05 세부 접수 기록은 팀 내부에만 보관함.","",legend,'']
for name in owners:
 team += ['## '+name,'',team_table(by_owner[name]),'']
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
  back.extend([f'[담당별 작업과 제출물]({index})',f'[연구 진행 현황]({progress}#전체-실행-업무)'])
 detail=[
  f"# {colors[task_id[0]]} {task_id} · {t['title']}",'',
  '← '+' · '.join(back),'',
  '| 담당 | 기록 기간 | 당시 상태 |' if historical else '| 담당 | 기간 | 상태 |','|---|---|---|',
  f"| {t['owner'].replace(';','·')} | {period(t)} | {labels[t['status']]} |",'',
 ]
 if historical:
  detail += [
   f"> 기록 당시의 성과임. 이후 업무와 일정은 [현재 작업표]({index})에서 확인할 수 있음.",'',
   '## 산출물','',detail_links(t['deliverables']),'',
   '## 당시 확인 내용','',link_mentions(t['acceptance'],detail_dir).rstrip('.')+'.',''
  ]
 else:
  detail += [
   f"- **목적** {detail_links(t['purpose'])}",
   f"- **먼저 필요한 작업** {deps(t)}",
   f"- **준비 자료** {detail_links(t['inputs'] or '관련 원문과 현황 보고서')}.",'',
   '## 실행 순서','',
   *[f'{i}. {detail_links(step)}.' for i,step in enumerate(t['steps'].split('|'),1)],'',
   '## 제출물','',detail_links(t['deliverables'])+'.','',
   '## 완료 기준','',detail_links(t['acceptance']).rstrip('.')+'.',''
  ]
 write_view(R/detail_dir/f'{task_id}.md','\n'.join(detail))
print(f'Task detail pages: {len(active)} active, {len(history)} historical')

