# 현행 문서 관리 기준 (2026-12-25)

상태·담당·기간은 [업무 원장](../management/tasks.csv)을 따름. 업무 기간에는 날짜만 표시함. 주최 측 등록·심사 시각은 [행사 안내](FINAL_EVENT.md)에서 별도 관리함. [결정 목록](DECISIONS.md)의 현행 발표 운영은 DEC16–25, 평가 이력은 DEC15 및 유효한 DEC14 기준임.

| 분야 | 기준 |
|---|---|
| 업무/제출/기한/상태 | [tasks.csv](../management/tasks.csv), [자동 생성 업무표](TEAM_TASKS.md) |
| 개발 업무 번호 | [C01–C11 목록과 이전 번호](../deliverables/C/). 12/23부터 시설 지도 C07, 화면 개선 C08, 시연 준비 C09를 사용함 |
| 연구 설정 | [config.yaml](../config.yaml) |
| 평가 설계/실행 | [평가 규격](EVALUATION_PROTOCOL.md), [L02 설정](../deliverables/L/L02/evaluation_config.json), [허용자료](../deliverables/L/L02/corpus_manifest.json) |
| 채점 세부 | 팀 내부 rubric/Gold 열람 허용; 실제 채점 단계 및 개발 활용 제한; 공개 설정의 형식 규칙과 일치 |
| 시연과 현장 발표 | [참석·배점](FINAL_EVENT.md), [운영안](DEMO.md), [모니터 전시](MONITOR.md), [검증 양식](../templates/demo_check.csv) |
| 2023 개정 | 12/23 [E05 v1.0.1](../deliverables/E/E05/) 검산·팀 공유 완료. 12/24–12/27 허재영 [C10](tasks/C10.md)·[C11](tasks/C11.md) 웹 반영 → 김선우 최종 점검 |
| 기존 에너지 | [E01 산식](../deliverables/E/E01/formulas.md), [계수](../deliverables/E/E01/energy_factors.csv), [해석 규격](ENERGY_SPEC.md) |
| 보안 | [평가 접근 통제](EVALUATION_ACCESS_CONTROL.md) |
| 변경 이력 | [과거 기록 목록](HISTORY_INDEX.md); 날짜별 manifest는 해당 배포 당시 증빙 |

- 설정의 `completion_report_dates`는 실제 착수일을 모를 때 완료를 확인한 날짜를 보존함. C09 기간은 12/23으로만 표시하고 근거와 범위는 [C09](../deliverables/C/C09/)에 기록함. 기말고사 기간과 겹치는 C08·P02·P03·G05, 크리스마스 휴식과 겹치는 P04·G06·P05·C10·C11의 작업 기간은 원장과 동일하게 설정함.
- [연구 진행 현황](../PROGRESS.md)과 [담당별 작업표](TEAM_TASKS.md)에서 같은 작업 ID를 누르면 동일한 상세 페이지가 열림. 상단 링크로 진행 현황과 담당자별 표에 돌아갈 수 있음.
- [기존 성과](../PROGRESS.md#기존-성과)의 H 작업은 당시 산출물과 확인 내용을 별도 페이지에 표시함. 실행 업무 집계에서는 제외함.
- 업무 변경 시 원장과 `config.yaml`의 기준일을 갱신한 뒤 `python scripts/update_trackers.py`로 두 업무표와 `docs/tasks/<작업 ID>.md`를 함께 생성함. `python scripts/update_trackers.py --check`로 누락과 불일치를 점검함.
- `python scripts/check_plan.py` 및 `python scripts/check_release.py`를 저장소 루트에서 실행. 후자는 저장소 내부 링크/생성 문서/비공개 파일명·알려진 충돌 패턴·기준 데이터 해시를 점검함. 외부 접속 및 실제 API는 별도 검증함. `--release`는 이번 배포 변경 해시 검증에만 사용하며 이후 정상 변경에는 사용하지 않음. 자동 검사로 모든 의미상 모순이나 실제 접근통제를 보증하지 않음.
- 기존 P03 그림 묶음 두 개는 커밋 `d3bf137`의 경로와 SHA-256이 모두 일치할 때만 정적 검사를 통과함. 각 32개 PDF·CSV 항목으로 구성된 기존 공개본임. 내용 변경·경로 변경·새 ZIP은 차단함.
- 11월 검토·지침 PDF 4건에는 12/23에 정정한 일정을 표시함. 변경 전 원문과 당시 해시는 [과거 기록](HISTORY_INDEX.md)에 연결함.
- 12/24–12/26 [G06](tasks/G06.md)에서 김선우가 전시 내용과 형식을 정하고 자료를 준비함. `python scripts/check_demo.py --html`로 생성하는 전시 예시는 선택적으로 참고할 수 있음. 대체 시연용 HTML은 기존 절차대로 준비함. 모니터 연결과 재생은 [12/29 P08](tasks/P08.md)에서 장비 사용이 가능할 때만 확인함.
- 12/26–12/27 [G07](tasks/G07.md)에서 노트북·모바일 접속과 오프라인 예시를 사전 시험하고 전시·발표 자료를 확정함. 웹·QR·영상 사용은 C10·C11을 반영한 최종 버전의 확인 결과에 따름. 테이블 위 QR 사진 인쇄본으로 접속·조작·재접속에 성공한 경우에만 `printed_qr_verified`를 참으로 기록함. QR 원본·실물 시험 기록·통화 원본은 팀 내부에 보관함.
- [P06](tasks/P06.md)은 12/26–12/28 개별 AI 학습, [P07](tasks/P07.md)은 12/28 개인 지참물 점검임. 두 작업 모두 제출·공유·완료 보고 없음.
- **웹 반영 순서**　[DEC25](DECISIONS.md)와 [C10](tasks/C10.md)·[C11](tasks/C11.md)을 따름. 12/23 E05 인계서와 12/24 P04 원본 자료에 남은 당시 배포 일정과 순서는 적용하지 않음. 두 자료의 원본과 해시는 유지함.
- 과거 문서/manifest는 현행 실행 지시 아님. C01 기준 코드는 역사적 구현이며 실행용 보안/에너지 수정은 C02–C04에서 실시.
- **당시 계획(11월 말)** L05 독립 인간 채점·선정/검증 자료와 추가 비교 집계(미실행 사유 포함)를 확인하고 C05 실제 수동 프롬프트·모델 설정·루브릭·선정 근거·해시를 최종 답변 열람 전에 동결함. DSPy는 11/28 회의에서 제외 확정. C03/L04 실제 API·접근통제·형식 및 실제 개발 활용 검토 미통과 시 L06 실행 금지. L07은 L06의 동일 저장 응답만 사용함.
- 비공개 평가자료는 별도 공개 승인 전까지 평가 종료 후에도 보호. 팀 내부 단체방 및 회의는 열람 허용; 외부 공개 화면·회의록에는 집계 및 오류 유형만 제공. [팀 공유 정책](TEAM_SHARING_POLICY.md) 참조.
- **당시 계획(11월 말)** 원본 수치나 평가문항은 이번 수정 범위 아님. 실제 API·접근 통제·독립 채점·계산 기능은 기존 후속 업무에서 검증.

- 11/28 회의 결정 이력 · [11/28 회의록](../deliverables/G/G02/meeting_1128.md). `--release` 기본값은 [11/30 C03 보완 manifest](C03_PATCH_MANIFEST_20261130.json)이며 기존 replace_files 형식의 C03 배포 전용임. 과거 배포는 해당 시점 커밋에서 `--manifest`로 당시 manifest를 명시하여 검증. 최신 커밋에서 과거 manifest의 해시가 다른 것은 후속 수정에 따른 정상 이력일 수 있음. 담당자 내부 ZIP·scoring_rubric/split 원본은 이번 첨부에 없어 수정하지 않았으며 향후 내부 원본 확인 시 현행 지침과의 일치 여부를 대조함. L06은 후보 API 응답 수집 및 사람 수동 확정, L07은 승인된 별도 심사 API 운영을 기준으로 함.

## 11/29 변경 예외

- **당시 계획(11월 말)** D03·E03·L04·C04 due만 11/30로 변경. G03은 cancelled·11/29 취소 이력으로 보존, G02만 이력상 선행. C05/C06/E04/L06의 의존관계만 [변경 기록](SCHEDULE_CHANGE_20261129.md)에 따라 갱신. 나머지 담당·시작일·마감·상태 유지.
- **당시 계획(11월 말)** G04의 L06/E04/L07 및 P03의 C06 연결은 확보 결과 반영 관계. 미완료 때문에 회의·포스터를 일괄 연기하지 않음. L06의 필수 실행 승인 조건은 엄격한 차단 조건.
- **당시 계획(11월 말)** 같은 날짜라도 자료 확보·검증 증빙 전 실제 연결·실행·완료 판단 금지. 새 회의·추가 마감·상호 검수 업무 없음. 과거 문서·PDF 원본은 [변경 이력](HISTORY_INDEX.md)에 연결한 커밋에서 보존하고 날짜별 manifest는 당시 배포 이력으로 유지하며 현행 안내와 구분.

## 11/30 C03 제출 검토

- [C03 제출·실행 안내](../deliverables/C/C03/README.md) · [검토 결과](../deliverables/C/C03/REVIEW.md). 12/2 수정 버전 실제 실행·접근통제·`app_commit` 증빙 확인으로 완료 전환. 내부 원문·payload·색인은 비공개 유지하며 이전 검토는 이력으로 보존.
- **당시 계획(11월 말)** 제출 기록 검토와 독립 API·원문 재검증 구분. 최신 코드 실행 승인 및 L06 허용 상태는 변경하지 않음.

12/5 C05·L06 완료 승인, 12/6 L07 완료 승인. [L07 결과와 검증 한계](../deliverables/L/L07/RESULTS.md) 참조.

## 날짜별 무결성 검증

저장소 루트에서 실행함. [12/6 정비 manifest](REVISION_MANIFEST_20261206.json)는 `6b32a66` 별도 작업 트리에서 후속 검증기의 절대 경로로 호출함. 예: `python /path/to/followup/scripts/verify_revision_manifest.py --manifest docs/REVISION_MANIFEST_20261206.json`. [후속 정비 manifest](REVISION_MANIFEST_20261206_FOLLOWUP.json)는 해당 후속 커밋에서 `python scripts/verify_revision_manifest.py --manifest docs/REVISION_MANIFEST_20261206_FOLLOWUP.json`으로 검사함. 각 files 목록을 base_commit부터 해당 커밋까지의 Git 변경 목록과 대조하며 manifest 자체만 제외함.

D04 공개본은 `python scripts/verify_d04_public.py`로 [12/6 공개본](D04_PUBLIC_SNAPSHOT_20261206.json)의 파일 목록과 해시를 검증함. 지도 업무가 C07로 바뀌어 [12/23 공개 안내문 3개](D04_PUBLIC_NOTICES_20261223.json)의 연결 문구만 갱신함. D04 원본 파일명과 데이터는 그대로 보존함. 원본 제출 기준 검사는 `1685d7e` 별도 작업 트리에서 `python deliverables/D/D04/verify_D04.py`로 실행함. Windows에서는 `git -c core.autocrlf=false clone`으로 받아야 해시가 맞으며, 이때 공개본 검사는 통과하나 원본 제출 기준 `verify_D04.py`는 경로 구분자 문제로 실패하므로(`PYTHONUTF8=1`로도 해결 안 됨, 12/9 확인) Linux·macOS 또는 WSL에서 실행함.
