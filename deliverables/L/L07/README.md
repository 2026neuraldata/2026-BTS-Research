# L07 | 심사위원 API 일괄 평가 및 비교 자동화

> L07 전용 구현 지침. 기존 L01~L05, C05, C03 실행기 및 평가 규격은 읽기 전용으로 유지함. C05 프롬프트는 사람이 설계하되 실행은 API로 자동화함. 이 문서는 구현 요구사항이며 실제 채점 완료 증빙이 아님.

## 1. 실행 목표 및 선행 조건

- L06에 확정 저장된 동일 답변과 인간 점수, C05에서 최종 답변 열람 전 동결한 실제 심사 모델/버전·프롬프트·루브릭·설정·실패 정책 사용.
- Gemini 주/GPT 교차는 잠정 선정 결과임. 실제 대상은 C05 확정본을 그대로 읽음. Claude 예비 자동 추가·모델명 추정·설정 변경 금지.
- L06 미실행/미완료, C05 동결/실제 API 검증 미확인, 인간 채점 미확정, 입력 해시 불일치 시 실행 금지. L05 자료 부족은 기존 승인 규칙과 기록된 한계로 처리하고 필수 검증은 생략하지 않음. L05에 추가 작업/재실행 요구 금지.

## 2. 구현 파일 및 실행 명령 (신규 구현 계약)

| 파일 | 함수 및 역할 |
|---|---|
| `run_l07.py` | `preflight()`, `build_judge_plan()`, `build_payload()`, `dispatch_one()`, `resume_batch()`: 입력 검증, 심사 작업 자동 생성, API 실행 및 기록 |
| `judge_adapters.py` | `load_frozen_config()`, `call_judge()`, `parse_result()`: C05 고정 설정을 읽어 제공사 API에 전달하고 응답을 공통 형식으로 변환 |
| `analyze_l07.py` | `normalize_winner()`, `compare_human()`, `summarize_pairwise()`, `export_tables()`: 점수 검증·승자 정규화·통계/제출 파일 자동 생성 |
| `test_l07.py` | 가상 답변 및 mock judge를 사용한 120/160 작업 수, 오류·재개·양순서·집계 시험 |

실제 파일은 추가 구현해야 함. 제공사 SDK/동결 설정 형식은 실제 C05 인계 후 확인하며 원본을 수정하지 않음. Python 표준 라이브러리와 승인된 SDK만 사용. 다음은 구현 후 제공할 CLI 계약임.

```bash
python deliverables/L/L07/run_l07.py plan --manifest "<PRIVATE>/l07_manifest.json" --workdir "<PRIVATE>/L07"
python deliverables/L/L07/run_l07.py execute --manifest "<PRIVATE>/l07_manifest.json" --workdir "<PRIVATE>/L07" --workers 1
python deliverables/L/L07/run_l07.py status --workdir "<PRIVATE>/L07"
python deliverables/L/L07/run_l07.py resume --manifest "<PRIVATE>/l07_manifest.json" --workdir "<PRIVATE>/L07" --workers 1
python deliverables/L/L07/analyze_l07.py finalize --manifest "<PRIVATE>/l07_manifest.json" --workdir "<PRIVATE>/L07"
python -m pytest deliverables/L/L07/test_l07.py -q
```

`<PRIVATE>`는 저장소 밖 내부 평가 전용 경로임. `plan`/`status`/mock 시험은 API 호출 없음. `execute`/`resume`는 승인 검사 통과 후만 가능. 필요 시 `--judge <frozen_judge_id>` 필터로 승인된 제공사 작업을 분담하되 동일 배치 계획·해시·상태를 유지하고 중복 실행 금지. 다른 사람에게 API 키를 전달하지 않음.

## 3. 입력과 사전 검사

`l07_manifest.json`에는 다음 실제 정보와 해시를 기록함. 예시값으로 승인하지 않음.

| 입력 | 확인 기준 |
|---|---|
| `batch_id`, `l06_batch_id`, `l06_approval_evidence` | L06 실행·인간 채점 완료 증빙, 기존 승인 조건 |
| `final_responses_path/sha256`, `human_scores_path/sha256`, `blind_map_path/sha256` | 고정 응답 60개 예정 키, 인간 채점 확정, 일대일 매핑 |
| `judge_config_path/sha256`, `judge_prompt_paths/sha256`, `rubric_path/sha256`, `freeze_evidence` | C05 승인된 실제 파일 및 최종 답변 열람 이전 동결 증빙 |
| `questions_path/sha256`, `gold_path/sha256`, `exposure_review_id` | 승인된 평가 전용 원문/정답, 노출 검토 |
| `approved_judge_ids`, `budget_usd`, `approved_by`, `approved_at` | C05에 실제 승인된 심사위원 및 예산/승인 |

- API 어댑터는 동결된 실제 provider/model ID, 프롬프트 내용, 호출 파라미터, 출력 형식, 재시도 정책을 변경 없이 전달함. SDK 자동 재시도가 동결 정책과 중복되지 않게 설정함. 실제 반환 모델이 승인 모델/버전과 맞지 않으면 결과를 실패로 남기고 배치를 중지하여 담당자 확인.
- 실제 C05 파일 스키마가 확정되기 전에는 모델명/파라미터/프롬프트를 추정해 하드코딩하지 않음. 필요 시 읽기 전용 매핑 어댑터를 L07 내부에 작성하고 매핑과 동결 파일 해시를 기록함. 새 프롬프트 또는 출력 스키마가 필요한 경우 기존 승인 절차에 따라 담당자 판단을 요청하고 L07 단독 변경으로 동결을 우회하지 않음.
- 인간 점수는 API 채점 입력에 보내지 않음. 후보 모델 입력과 분리된 심사 환경에서 현재 평가 문항, 승인된 Gold/근거 기준, 현재 블라인드 답변만 전달함. L06 저장 답변 원문 재생성·수정·요약하여 대체 금지.
- 비밀키는 환경변수/승인된 비밀 저장소, 실제 자료·로그는 내부 전용. 웹 채팅으로 API 실행 성공을 대체하지 않음.

## 4. 자동 작업 목록: 60개 개별 답변 + 80개 Pairwise / 심사위원 1종

| 종류 | 작업 키 | 주·교차 2종 예정 수 |
|---|---|---:|
| 개별 MCQ/G-Eval | judge_id, blind_response_id, metric(동결 프롬프트가 분리 실행일 때) | 답변-심사위원 조합 120 |
| Pairwise | judge_id, question_id, pair_id, presentation_order | 160 |

개별 답변은 심사위원당 60개. MCQ 및 G-Eval이 C05에서 별도 프롬프트라면 호출 작업을 분리함. Pairwise는 20문항 × C/A, C/B × 양순서 2회 = 80판정/심사위원. **실제 호출 횟수는 지표별 분리·실패·재시도에 따라 달라짐.**

```text
for judge in frozen_approved_judges:
    for response in frozen_l06_responses: plan individual evaluation
    for qid in approved_questions:
        for pair in ((C,A),(C,B)):
            plan order=(left,right)
            plan order=(right,left)
```

- 개별 평가와 Pairwise는 각각 독립 호출. 이전 문항·평가 결과를 새 문맥에 넣지 않음. Pairwise는 같은 문항의 동일 원답 두 개만 비교하며 `left_id/right_id`를 블라인드 ID로 지정, A/B/C 라벨·모델명·인간 점수 비공개. 양순서는 양쪽 위치를 실제로 바꾸어 실행함.
- 내용 없는 실패 응답의 G-Eval/Pairwise는 평가불가로 예정 키에 남기고 `null` 기록. MCQ는 고정 규칙상 실패 응답의 별도 처리 기준을 적용하되 심사위원이 실패한 것과 후보가 실패한 것을 혼동하지 않음. 없는 답변을 새로 생성하지 않음.

## 5. 실행·재개·오류 처리

L06 README의 checkpoint/단일 writer/비용 및 병렬 처리 원칙을 L07 전용으로 동일 적용함(기존 L06 파일을 수정하거나 덮어쓰지 않음).

- L07 작업 키에 UNIQUE 제약을 두고 시작 전 PENDING→RUNNING, 원문·시도 로그 저장 후 SUCCESS/FAILED 또는 NOT_APPLICABLE을 트랜잭션으로 기록함. 미실행은 NOT_RUN, 불명확한 중단은 UNCERTAIN으로 구분. 모든 예정 키 보존.
- 재개는 동일 manifest/응답/인간 점수/동결 설정/계획 해시에서만 허용함. 종결된 성공/실패를 다시 실행하지 않음. 미확정 상태는 기존 정책과 담당자 판단을 기록하고 임의 재호출 금지. 공급자 멱등성이 확인되지 않으면 정확히 한 번의 API 호출을 보장하지 않음.
- `--workers 1` 기본. provider별 동시 요청 수·RPM/TPM·429 및 예산을 확인한 후 검증된 제한 병렬 실행 허용. Gemini와 GPT 작업은 상호 독립적으로 동시 실행 가능하나 고정 설정과 단일 기록 체계를 유지함. 동결 재시도 정책만 적용하고 SDK/외부 반복 중복 금지.
- `judge_raw.jsonl` 내부 기록: job_key, request_id(제공되는 경우), batch_id, judge_id, provider, requested/served model ID, 실제 설정/프롬프트/입력/응답 해시, raw_response, attempts, latency, token usage, cost(미확보 null), failure_reason, status, timestamp. API 키·인간 점수 제외. 출력 형식 검증 실패는 임의 보정/재요청 금지.
- 진행 화면에는 제공사별 예정/종결/실패/미실행/불명확/경과시간·비용만 표시함. 공급자별 통신 오류·예산 초과 시 사유 기록 후 추가 요청 중지. 실패는 null; 미실행은 성공이 아님.

## 6. 자동 파싱·통계 계산

### 6.1 개별 점수

- C05의 실제 응답 스키마를 검증하고 공통 출력 컬럼으로 연결함. MCQ 0/1/2 정수, G-Eval 정확성·근거 충실성·조건/단위 준수 각각 1~5 범위 유지. 범위·자료형·필수 필드 위반은 실패(null) 처리, 잘못된 숫자 강제 변환 금지. 서로 다른 척도 합산 금지.
- `human_scores.csv`의 확정 점수와 `blind_response_id`로 one-to-one 연결. 심사위원별 유효 대응수 n, 예정 수, 실패/미실행/평가불가 수를 함께 보고함.
- MCQ 일치율 = 동일 점수 유효 대응수 / n. MAE = sum(abs(judge_total-human_total))/n. n=0이면 NA. 인간 2점과 G-Eval 1~5점의 직접 MAE를 산출하지 않음. G-Eval은 기존 동일 척도 참조가 있는 경우에만 대응 비교하고 그렇지 않으면 각 차원 분포/평균과 유효 n 보고.
- 사람 점수 0~2 × 심사 점수 0~2 교차표 및 불일치 사례 ID/방향을 자동 생성함. 실제 점수/실패를 임의 보정하지 않음.

### 6.2 Pairwise 방향 정규화

- API 반환의 승자 표현을 승인 스키마에 따라 LEFT/RIGHT/TIE로 해석하고 원문·원판정 보존. 매핑: left/right가 C인지 비교군인지 고정 `blind_map`으로 판정하여 C_WIN/C_LOSS/TIE로 변환함. 실패/불가 null.
- 예: 순서1 C-A에서 LEFT, 순서2 A-C에서 RIGHT이면 모두 C_WIN → 순서 일치. 둘 다 LEFT이면 C_WIN과 C_LOSS → 순서 불일치. 원판정 문자열만 비교하지 않음.
- C/A, C/B를 별도 집계. 양순서 각각의 승/무/패 및 유효 판정 수 보고. 두 방향 모두 유효한 문항만 순서 불일치 분모에 포함함. `order_disagreement_rate = inconsistent_pairs / valid_two_order_pairs`. 분모 0이면 NA. 개별 점수 비교와 독립 Pairwise 결과를 구분함. 양순서를 독립 표본으로 일반화하지 않음.

## 7. 기존 필수 산출물

| 파일 | 필수 출력 |
|---|---|
| `judge_scores.csv` | judge_id, blind_response_id, question_id, MCQ 점수, G-Eval 3차원, 실제 모델, status, failure_reason, raw_log_ref |
| `pairwise_results.csv` | judge_id, question_id, pair_id, order, left/right ID, 원판정, normalized_winner, order_disagreement, status, failure_reason, raw_log_ref |
| `human_judge_comparison.csv` | 심사위원/조건/분야별 유효 n, 예정 n, 실패/미실행, MAE, 일치율, 불일치 수, G-Eval 별도 차원 요약 및 Pairwise 별도 집계(행 유형 구분) |

기존 파일명·평가 항목 유지. 원문/로그/체크포인트/승인 및 해시 증빙은 내부 단체방 제출. 공개 GitHub에는 문항/Gold/개별 응답/심사 프롬프트/개별 점수/비밀키 포함 금지. 승인된 집계만 공개 가능함.

## 8. 테스트 및 완료 기준

| 테스트 | 통과 기준 |
|---|---|
| L06 미완료/C05 미동결/해시 불일치 | API 호출 0 |
| 20문항 × A/B/C × 심사위원 2종 | 개별 답변-심사위원 조합 120, Pairwise 예정 160; 중복 키 없음 |
| 실제 응답 없음/모델 변경/형식 실패 | 예정 키 유지, 실패/불가 null, 자동 모델 교체/재생성 없음 |
| 양순서 LEFT/RIGHT/TIE 예제 | 조건 기준 방향 정규화 정확, 한 순서 실패는 불일치 분모 제외 |
| 인간 점수 매핑·집계 | 일대일 ID 연결, MCQ MAE/일치율·유효 n 정확, G-Eval 합산 금지 |
| 중단·재개·중복·병렬 | 종결 키 재호출 0; 불확실 상태 기록; 단일 기록 무결성 |

기존 L07 완료 기준을 모두 충족하고 승인된 API 실행/실패/한계 증빙, 예정 키 및 세 필수 파일을 확보해야 함. 실제 API 미실행·필수 검증 미통과는 완료로 과장하지 않음. 12/3 G04에 미확보 평가를 확정 성과로 포함하지 않음.

참조: [L02 평가 설정](https://github.com/2026neuraldata/2026-BTS-Research/blob/88ef4dd11cdebeec3e03ad8ab5b4d026c9c88707/deliverables/L/L02/evaluation_config.json), [평가 규격](https://github.com/2026neuraldata/2026-BTS-Research/blob/88ef4dd11cdebeec3e03ad8ab5b4d026c9c88707/docs/EVALUATION_PROTOCOL.md). 실제 C05 고정 파일의 구체적 구조는 원격 main에서 아직 확인되지 않음.
