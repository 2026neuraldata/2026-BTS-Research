# L06 | 최종 후보 답변 수집 및 인간 채점 자동화

> 적용 범위: L06 전용 구현 지침. 기존 C03 실행기, L01~L05, C05, 평가 규격과 실제 승인 조건은 읽기 전용으로 유지함. 이 README는 구현 요구사항이며 실제 실행 완료 증빙이 아님.

## 1. 목표와 변경하지 않는 조건

- L01 최종 20문항 × A/B/C = 예정 응답 60건. Q1~Q10 실험, Q11~Q20 문헌이라는 기존 구분을 사용하되 실제 question_id 문자열은 승인된 원본 그대로 사용함.
- A: 자료 미제공, B: 동일 원자료 일반 조회, C: 동일 원자료 + 전문 도구. 동일 기반 모델/공통 설정, 문항마다 새 세션, 각 조건 1회 실행 유지.
- API 답변 생성, 형식 검사, 정답 일치, 파일 생성 및 집계 자동화. 이건희 1인의 블라인드 인간 근거 채점은 LLM 보조 없이 유지함.
- 기존 마감·담당·상태·의존관계·문항·Gold·루브릭 변경 금지. 이번 지침만으로 L06 실행 승인 또는 완료 처리 금지.

## 2. 실행 파일과 인터페이스 (신규 구현 계약)

아래 파일은 **추가 구현할 파일명**이며 현재 존재하거나 테스트를 통과했다고 간주하지 않음. L06 폴더 안에만 작성함.

| 파일 | 역할 / 주요 함수 |
|---|---|
| `run_l06.py` | `preflight()`, `build_plan()`, `dispatch_one()`, `run_batch()`, `resume_batch()`: 승인·해시 검사, 60개 키 생성, C03 호출, 체크포인트 |
| `score_l06.py` | `validate_response()`, `score_option()`, `export_blind_sheet()`, `merge_human_scores()`, `summarize()`: 정답 판정·인간 채점표·집계 |
| `test_l06.py` | 가상 문항·mock runner로 실행 계획, 접근통제, 실패·재개·채점·집계 시험 |

Python 표준 라이브러리(csv/json/hashlib/sqlite3/pathlib/concurrent.futures 등)를 우선 사용하고 C03의 기존 의존성을 재사용함. 새 SDK가 필요하면 L06/L07 전용 환경에만 설치하며 C03/C05 원본 의존성 파일 수정 금지.

### 2.1 실행 예시 (구현 후 지원해야 할 CLI)

저장소 루트에서 실행함. `<PRIVATE>`는 저장소 외부 접근통제된 평가 담당자 전용 폴더, `<RUNNER>`는 허용 자료가 준비된 실제 C03 통합 실행기의 절대 경로임. 아래 경로는 예시이며 실제 경로로 대체함.

```bash
python deliverables/L/L06/run_l06.py plan --manifest "<PRIVATE>/l06_manifest.json" --runner "<RUNNER>/runner.py" --workdir "<PRIVATE>/L06"
python deliverables/L/L06/run_l06.py execute --manifest "<PRIVATE>/l06_manifest.json" --runner "<RUNNER>/runner.py" --workdir "<PRIVATE>/L06" --workers 1
python deliverables/L/L06/run_l06.py status --workdir "<PRIVATE>/L06"
python deliverables/L/L06/run_l06.py resume --manifest "<PRIVATE>/l06_manifest.json" --runner "<RUNNER>/runner.py" --workdir "<PRIVATE>/L06" --workers 1
python deliverables/L/L06/score_l06.py prepare --workdir "<PRIVATE>/L06" --gold "<PRIVATE>/gold.jsonl" --rubric "<PRIVATE>/scoring_rubric.md"
# 이건희가 blind_human_input.csv의 근거 점수·사유만 입력, 확정 후 저장
python deliverables/L/L06/score_l06.py finalize --workdir "<PRIVATE>/L06" --human "<PRIVATE>/L06/blind_human_input.csv"
python -m pytest deliverables/L/L06/test_l06.py -q
```

`plan`/`status`/mock 시험은 외부 API를 호출하지 않음. `execute`/`resume`는 실제 필수 승인 확인 후에만 호출 가능함. 실행 시 예상 60건과 선택된 실제 모델·작업 버전·비용 상한을 표시하고 실행자가 승인된 manifest를 확인함. 중단 시 `resume` 사용; `execute`로 기존 디렉터리를 덮어쓰지 않음.

## 3. 사전 검사 및 권한 분리

`l06_manifest.json`은 내부 실행 증빙용이며 새 연구 설계가 아님. 다음 필드를 실제 승인 근거에서 채움(모든 경로/해시는 실제 파일 기준; 임의 값 또는 자동 true 금지).

| 필드 | 의미 |
|---|---|
| `batch_id`, `approved_by`, `approved_at`, `approval_evidence_paths` | 배치 식별·담당자 및 실제 C03/L04 검증, L05 인계, C05 동결, 실제 개발 활용/노출 이력 승인 근거 |
| `questions_path`, `questions_sha256`, `gold_path`, `gold_sha256`, `rubric_sha256`, `exposure_review_id` | 최신 내부 문항/정답/기준 및 노출 검토 기록 |
| `app_commit`, `runner_sha256`, `logic_sha256`, `release_sha256`, `corpus_manifest_sha256`, `config_sha256` | 승인된 실제 코드와 설정, B/C 네 원자료 검증 증빙 |
| `candidate_model_id`, `generation_settings`, `judge_freeze_sha256`, `budget_usd` | 실제 반환 모델, 공통 설정, C05 동결 해시 및 실행 예산(담당자 지정) |

- 기존 승인 상태가 false/미확인 또는 증빙 누락이면 실행 금지. 이 변경으로 L02/config.yaml 승인 플래그를 바꾸거나 우회하지 않음. 정상 승인 절차에서 담당자가 별도로 처리할 사항임.
- 파일 바이트 SHA-256 일치, 문항 ID 20개 고유, 승인된 분야 구분 각 10개, Gold ID 일대일 일치, 코드/자료/설정·실제 접근통제 통과를 검사함. 기존 최종 실행 환경 변경은 재검증 대상으로 분리함.
- 평가자 프로세스만 전체 문항과 Gold를 읽음. 후보 실행 전용 작업공간/계정에는 현재 문항 1개와 허용된 실행기·자료만 배치함. 파일 ACL 또는 동등한 격리로 Gold/전체 질문/채점자료 접근 차단을 실제 검증함. 단순히 prompt에서 빼는 것으로 대처 금지.
- 후보 프로세스에는 `question_id`, `title`, `question`, `options`만 전달함(공통 instruction은 기존 runner 사용). Gold/루브릭/사람 점수/다른 문항/운영용 추가 자료 전송 금지. API 키는 환경변수/승인된 비밀 저장소에서 읽고 로그 및 GitHub에 저장 금지.

## 4. 실제 배치 실행 구현

### 4.1 C03 실행기 재사용

확인된 원격 기준 파일: `deliverables/C/C03/app/eval_runner/runner.py`.
- `run_one(q, variant, cl, pages=None, author=None)`은 문항 1개 × 조건 1개를 실행하고 dict를 반환함. 매번 새 messages를 구성하며 API 호출·도구 사용·응답·실패·시간·토큰 등을 기록함.
- CLI: `python runner.py --variant B --question <single_question.json> --author <author>`; 결과를 `out/responses.jsonl`에 append함. **CLI stdout은 전체 응답 로그가 아님.**
- 권장: 격리된 후보 worker에서 기존 `run_one()`을 호출하여 반환 dict를 평가자에게 전달하고 평가자가 단일 기록기로 저장함. C03 소스 수정 금지. CLI를 대신 쓰면 worker별 격리 복사본/로그로 분리하고 해당 호출의 question_id·variant·run_id를 대조한 후 병합함. 공용 append 파일에 동시 쓰기 금지.
- B/C의 `load_pages()`는 승인된 색인에서 worker별 한 번 로드하여 재사용할 수 있음. A에는 pages=None. `client()`는 worker별 재사용 가능. 세션의 messages는 재사용 금지. 코드를 수정하지 않고 검증된 corpus hash 및 색인 정책을 유지함.

### 4.2 계획과 체크포인트

```text
preflight(manifest) -> approved snapshot
plan = [(question_id, variant) for q in approved_questions for variant in ('A','B','C')]
assert 60 unique keys
for key in plan ordered by approved order:
    if terminal(key): continue
    atomically claim key (PENDING -> RUNNING)
    result = isolated_worker.run_one(single_question, variant)
    validate ID, code/config/corpus/model and response fields
    persist raw result and attempt log; commit terminal state atomically
export 60 planned keys with results/failures; preserve originals
```

- `batch_id/question_id/variant`를 UNIQUE 키로 하는 `checkpoint.sqlite3`(내부 전용) 권장. 상태 `PENDING`, `RUNNING`, `SUCCESS`, `FAILED`, `UNCERTAIN`, `NOT_RUN@. `SUCCESS/FAILED`는 종결된 실제 시도로 재호출 금지. `NOT_RUN`은 호출하지 못한 명시적 사유이며 성공이나 실제 호출 실패와 구별함.
- 호출 전 claim과 시작 기록, 호출 뒤 응답 저장/상태 변경을 단일 writer의 트랜잭션으로 처리함. 재개 시 동일 manifest와 해시를 강제하고 종결 키 건너뜀. RUNNING 중 프로세스 종료는 UNCERTAIN으로 전환하고 공급자/worker 로그에서 복구 가능 여부 확인. 요청 전달 여부가 불명확하면 임의 재호출 금지; 기존 정책에 따른 담당자 판단 기록. API 제공자의 멱등성 지원이 확인되지 않으면 exactly-once 호출을 보장한다고 주장하지 않음.
- `--workers 1`로 기본 실행. 비용·RPM/TPM·격리·로그 검증 후 2개 이상으로 제한 병렩화 가능. 한도 초과·429는 기존 C03 retry 정책을 우선 적용하고 큐에서 후속 요청을 일시 중지함. 외부 wrapper가 추가 retry를 수행하지 않음. 무제한 동시 호출 금지.
- C03의 전송 오류 재시도 1회, SDK 재시도 중복 금지, fallback 금지 유지. 오답·근거 부족·기권·형식 오류·영구 인증 오류 재호출 금지. 실제 모델/해시/금지 자료 접근 불일치 발견 시 배치 중지 및 영향 범위 기록. 미실행을 임의 실패 또는 정답으로 만들지 않음.
- 진행 표시는 `completed/60, success, failed, uncertain, not_run, pending, elapsed, cost(known/unknown)`만 출력함. 문제/Gold/응답/키를 콘솔에 출력하지 않음. 비용 미확보는 null/unknown; 상한 도달 시 추가 호출 정지. ETA는 실제 처리시간 기반 참고치만 표시함.

## 5. 정답 자동 채점과 인간 채점

`score_l06.py prepare`는 평가자 환경에서만 수행함.

1. `response` 원문(JSON 문자열)을 보존하고 기존 C03 `answer_error` 및 승인된 L02 형식 규칙을 적용함. 이미 기록된 호출/형식 실패와 로그를 교차 확인함. 의미에 맞게 JSON을 임의 복구하지 않음.
2. 유효 선택지를 공백 제거·대문자 정규화 후 Gold와 정확히 대조함. 파싱 실패, 무효 선택지, 후보 호출 실패, 오답/기권은 기존 규칙대로 0점. 유효 형식으로 정답이며 근거 부적합/누락이면 1점; 실제 필수 JSON 키 누락 등 스키마 실패는 승인된 형식 실패 규칙 우선. 불명확한 규칙 충돌은 승인 담당자에게 확인, 유리한 해석 금지.
3. 정답 여부 1점 + 근거 0/1점의 기존 루브릭 유지. 정답 응답의 근거/출처를 이건희가 LLM 보조 없이 독립 판단함. 오답/실패의 근거 점수는 규칙상 0, 자동 기록. 허위 출처 근거 0점, 출처 누락은 문항 기준에 따름. 판단이 필요한 오류 유형은 인간 확인.
4. `blind_response_id`는 조건을 추론할 수 없는 무작위 고유 ID를 1회 생성 후 고정. `blind_map.csv`는 별도 권한으로 보관. 블라인드 채점표에 ID, 문항, 답변, 필요한 Gold/문항별 근거 기준, 입력란 `human_evidence_score`, `reason`만 제공하고 모델명·조건·심사 점수·원래 실행 순서 제거. 인간 채점 전 모델 식별 메타데이터 및 심사 점수 노출 금지. 이건희는 정답·근거를 확인하지만 LLM의 심사 결과를 보지 않음.
5. `finalize`는 채점 대상 ID의 누락·중복, 0/1 범위, 정답일 때만 근거 점수 부여, 이유 기입을 검사함. 인간 점수·채점표 해시 및 확정 시각 기록. 임의 점수 입력 금지. 이후 기존 L07 결과 비교용으로 동일 ID 매핑을 사용함.

## 6. 산출물 및 집계

기존 필수 제출 파일명 유지. 내부 전용 경로에 저장함.

| 파일 | 필수 내용 |
|---|---|
| `final_responses.jsonl` | 예정 키 60개(실행 결과 또는 미실행 사유), 원문·실제 반환 모델·run_id·app_commit·설정/자료/프롬프트 해시·호출/도구/실패 로그·토큰·비용·시간, 기존 L02 필드 유지. 채점 필드와 분리 |
| `human_scores.csv` | blind_response_id, question_id, variant(확정 후 연결), option_score, evidence_score, total_score, reason, scoring_status, human_score_frozen_at |
| `evaluation_summary.csv` | A/B/C 걁건Ԁ�Ӯ2㲞�J3�vӲp�������}͍�ɕ̃��îC�.s�^C�s���ʧ���������nC��࿲
���0���C�"`��VӲ.s�Vc�΃�*P��ֳ�Ųv��V�� ����.��Z$���p�)�����ɽ�}�����̹ͥ��ـ�����䰁��ɽ�}�����������ɕ}ɕ�ͽ�����Ӳ� ��R����3�2 ���zC�>d��
��z0��2C�.���ֳ��샮"�v�
߶bW�.s
߶b��s
ߪʃ�'
߲�S��s
ߪ��
�
߲�S��s������ò�Ѓ��S������Ӳ� ��((���b#��T��î��V���������r��� ���b��p��.��2��*P�ò�C�r�p��>��V������.��Z$����fW��W�v ����>��p��
���ê΀���s����fW��T���w��C�v������c�~����Ӫ΃�Vc�� ��V+�v0���.���p���C�"`��^�*P��V�Ns�����z�v`�òr�p����jò� ��V+�v0�(�����V�����S�℃�fW�����£�vРϲ� �Ӳ� �����.p������������@��r��� ���>g�v�����V�
߲�ê�Ѓ��ê��󮚰��^ê�öV��(����Ӳ�����w��d聵������а����������а������}������.��Z$��*�v����î�t���<��23�v���VӲ.p���
Ӯ� ��.���Ӯ¤���s��p샪�ת�p���!Ջ�^C�*P�����@��
Ӳj���^�*P���S�Ns
ߪ����3�*��*�
߲*�v�Bp���G����0��NǮ�w�V��((���ܸ��ֳ�b�����t���<��f��0���ê��()���.s�^`�����î2 ���ê����)𴴵𴴵�)���*�v�����͔���VӲ.p�����6࿲zC��0���#�v��`���A$��b��p������ò�`���G�.���)�������î��V��\�ϲ�ê�Ё���΃�r���
����W�fW�z ������n��Ӳ^@��b�z�����V��Ǫ�s��0����.���)����W�
߲b��.�
ߪ�ê�3
߶bW�.t��b���c
߲�����.��2������ò�Ѓ�2C��T���<��z��.s�>���s��d����"`���nC������Ӳ�Ё�)����G�������0��z���p����G��ԁ��䰃��G����ݽɭ�ȁ���������
���z��b��p��샮�#���fT��jS�ʴ����>���î�t샲�G��ԃ���z����î� ��)���v�������C�Fp�������6࿲�ê�п�.��
����C�"`������p���"�v�
߲�G���
߮�S�r��r��`�����p��)�����V𿲆ê�Ѓ��G������b#��T�������f ��.��2���"`��v��`���z�v`���C�"`��^�v0��(+�����3�*��*���ת��3�r�p��.���p��f��0��2C��T���#�� ����ò�Ѓ�*�v���ת�𰃲.���p��ê�p��b#��T��
��^@��2�Vp���S������*��Vp���ê��.��2����>���v�������@��fW��T����ò�ЀӪ�p���s��p��23�v�
߲.��Z$���w��d��fW��Ӯ����fW�v�V������.��Z'
߮�#���fW
߶V�"`�����t����ڧ��ǲv ��f��0���Ӯ�`���<��
��r����î�t��0�߲v ��fW��W�Bp�0�؃���z���vG�.׮�0��
��j��V��(+��㲆��m�́�չ���t������輽��ѡՈ��������ٹ��Ʌ���ф����ص	QL�I�͕�ɍ��������ᕘё��ō������͔�ͅ�ᅈՈѐ��ٌ�����ܽ����ٕɅ���̽��̽�����م�}�չ��Ƚ�չ��ȹ�䤰�m0�ȃ����Ut������輽��ѡՈ��������ٹ��Ʌ���ф����ص	QL�I�͕�ɍ��������ᕘё��ō������͔�ͅ�ᅈՈѐ��ٌ�����ܽ����ٕɅ���̽0�0�Ƚ�م�Յѥ��}��������ͽ�����.���p��zG�^���vЃ�6P���s�.��vӮ�Ѓ�����*�v�Bp������v`��v�ö:c�vӲ*������fW�v�V��
