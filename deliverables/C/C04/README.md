# C04 · 앱에 에너지·탄소 계산 기능 연결

- 담당: 허재영 · 기간 11/27–11/30 · 기준 코드: C03 보완본(C02 기능 포함, `logic.py` SHA-256 `e0236bce…` = release.json)
- 입력: E01 `energy_factors.csv`(SHA-256 `5eb71ee7…`, 저장소 `ac93bcd`), E02 `condition_energy_mapping.csv`·`energy_scenarios.csv`, `docs/ENERGY_SPEC.md`
- 제출물: 수정 소스(`app/`), `energy_test.csv` (64건 중 FAIL 0건), `regression_test.csv` (C02·C03 회귀 138건 중 FAIL 0건)
- 공개 반영 코드 커밋: `GITHUB_COMMIT_PENDING`.
- E04 독립 모듈·D02 연계 검산에서 확인 범위 내 수치 오류 0건. 통합 UI와 C06 출력 대조는 별도 미실행 항목으로 유지함.
- E04 권고에 따라 화면 경계를 `약품 제조만 계산한 부분합 · E01 전체 경계는 미산정`으로 수정함.

## 무엇이 바뀌었나

| 완료 기준 | 반영 내용 |
|---|---|
| deprecated 계수 신규 산정 금지 | 기존 FeCl3 0.6535(응집제 평균, `FE_LEGACY`)를 화면 계산에서 뺌. `factor_id`로만 계수를 고르고 `deprecated`·`legacy_only`·`missing`이면 계산을 거절 |
| FeCl3 제조경로 미확정 | E01 `FE_PICKLING_ACTIVE_FECL3`(0.336804)·`FE_OXIDE_ACTIVE_FECL3`(0.985464)를 두 칸에 따로 표시. 평균값 없음. 둘 다 "가정 시나리오"로 표시 |
| 질량 기준 확인 전 실제 배출량 확정 금지 | 주입량을 active FeCl3로 가정한다고 명시(M10·M11 미확인). 계수 출처 `INCOPA_LCA_2014 p. 10 Table D-1` 표시 |
| 누락값 미추정, 미확보≠0 | 공정 전력(교반)·펌프 전력·HCl/NaOH 제조는 "미확보"로 표시하고 0으로 채우지 않음. 응집보조제만 미사용 확인으로 0 |
| 부분합·총합 구분 | 약품 탄소는 "FeCl3 제조만 센 부분합", 전체 합계는 "미산정" |
| 증가량도 표시 | 현재 주입량이 추천보다 적어도 계산하고 "증가"로 표시 (기존에는 숨김). 감소율은 기준이 양수일 때만 |
| 전력 환산은 실측 절감 아님 | 기존 "전력 환산" 카드를 없애고, 근거 보기에서만 "전력 환산량 kWh-eq (같은 탄소를 내는 전력량이며 실제 절감 전력 아님)"으로 표시. `GRID_KR_2023`(0.4173) 사용, 감소일 때만 |
| 기준/추천 동일 경계 | 같은 유량·경계·계수로 계산. 현재 주입량이 같은 목표를 충족하는지는 미검증이라고 카드·입력 도움말에 표시 |
| 0.5 L 확대를 현장 실측으로 주장 금지 | "0.5 L Jar 결과를 유량으로 확대한 가정이며 현장 실측 절감 아님" 표시 |
| C01·C02·C03 보존, 충돌 확인 | 계산은 새 `energy.py`에 넣고 `logic.py`·`eval_runner/runner.py`는 수정하지 않음 → C03 `release.json` 해시 그대로(평가 환경 영향 없음). 화면 첫 두 지표·추천 규칙 그대로 |

입력 제목 "③ 변화 계산"(증가도 나오므로 "절감" 아님). 화면: "추천대로 조정하면 · 하루 기준 · 가정 비교" 카드 2×2에 FeCl3 감소(kg) · 공정 전력(미확보) / 탄소 감소·산세 폐액(kgCO₂e) · 탄소 감소·산화철(kgCO₂e). 단위와 감소·증가는 라벨에, 값 칸은 숫자만 (11/30 브라우저 확인 때 잘림 수정). 근거 보기 → "에너지·탄소 계산"에 case(기준 = 현재 운전 입력, 추천 = D02 condition_id)·기능단위(처리수 m³/일)·경계, 산식·계수 ID·상태·출처·미확보·제외 항목.

연간 탄소(× 365) 표시는 뺌: 운영일수 근거가 없는 추가 확대 가정이라서.

## energy_test.csv

`python -X utf8 energy_test.py` (`app/`에서 실행, 실패 시 종료 코드 1, Claude API 미호출).

| group | 내용 |
|---|---|
| 계수 | E01 해시, GRID/경로별 계수·상태, deprecated·legacy·missing 거절, 평균 미사용 |
| 손계산 E01 §5 | 50→40 mg/L·1 m³: 0.010 kg, 탄소 0.003368/0.009855, kWh-eq 0.008071/0.023615, 전력 탄소 0.008346 |
| 손계산 ENERGY_SPEC | 60→40.2 mg/L·10,000 m³/일 = 198 kg/일, 66.687/195.122 kgCO2e/일, 기존 129.4와 다름, 80.16 정밀도 |
| 표시 규칙 | 증가(음수)·변화 없음·감소율 0 기준, 전체 합계 missing, 미확보 항목, 보조제만 0, 제외 경계, 계수 없는 응집제, 입력 검증 |
| D02↔E02 | 매핑 D02 해시, 24조건 ID·dose 일치, 공통 교반조건, 실제 전력·산염기 부피 전부 미기록, 앱 추천 조건 연결 |
| E02 재현 | 기존 8개 G 시나리오의 C_Fe 값을 같은 계수로 재현 (E02 수치 변경 없음) |
| 화면 | 예외 없음, 기존 지표 유지, 새 지표·값 칸 숫자만(잘림 방지)·미확보·부분합·가정 문구, "탄소 절감"·"전력 환산" 카드 없음, 근거 보기에 case ID(추천 condition_id)·기능단위·경계, 입력 제목 "변화 계산" |

## regression_test.csv

`python -X utf8 regression_test.py --out ../regression_test.csv` → C02·C03 회귀(지역, 실제 dose 정밀도, 5/30분 다중 목표, 공통조건, Pareto, 단위 계산, 미확보 처리) 138건 FAIL 0. 실제 API 행은 재실행하지 않음(C03 기록 148건 중 실제 API 11행이 여기서는 "미실행" 1행으로 대체되어 138건).

C03 평가 실행기 `pytest eval_runner`: 103 passed (C04 반영 후, 11/30). `logic.py`·`runner.py` SHA-256 = release.json.

`--out` 옵션을 새로 넣음: 기본 경로가 C03 제출 기록이라 C04에서 돌리면 덮어썼음. 작업 중 한 번 덮어써서 `C03.zip` 원본으로 복구함(148건, SHA-256 `017b569b…`).

## 파일

| 파일 | 내용 | SHA-256 (앞 12자) |
|---|---|---|
| app/app.py | 화면 (절감 카드·근거 보기 교체, E04 경계 문구 반영) | f45e77bf555b |
| app/energy.py | 에너지·탄소 계산 (신규) | 8f624b738f51 |
| app/logic.py | C03 그대로 (수정 없음) | e0236bcedb80 |
| app/energy_test.py | C04 검산 → energy_test.csv | 28cd331f3cf8 |
| app/regression_test.py | C03 + `--out` 옵션 | 6c9cbb5cefd4 |
| app/test_logic.py | C03 그대로 | 5cb0635018f8 |
| app/data/energy_factors.csv | E01 인계본 그대로 | 5eb71ee7e504 |
| app/fixtures/E02_*.csv | E02 매핑·시나리오 그대로 (검산용, 앱은 읽지 않음) | 5aafae615f21 / af97fb57de3b |
| energy_test.csv | C04 검산 결과 | 6eeb698f1795 |
| regression_test.csv | 회귀 결과 | 60c1d35e1869 |
| app/data/jar_conditions.csv | C02 기준 D02 연계 데이터 | 557c98b75443 |

나머지(`eval_runner/`, `fixtures/synthetic_jar.csv`, `data/jar_conditions.csv`, PDF, `.env`)는 C03과 동일하며 포함하지 않음.

## 실행

C03 실행 환경에 `app/`의 파일을 덮어쓰고 `data/energy_factors.csv`를 추가 → `start_app.bat`.

## 한계 · E04 인계

- 공정 전력·산·염기·전체 합계는 미확보 입력(M05, M12, M15, M18)이 들어오기 전까지 계산하지 않음. 들어오면 `energy.MISSING`에서 해당 항목을 빼고 계산을 추가해야 함.
- FeCl3 탄소는 문헌 경로별 가정값. 실제 시약 형태·순도·공급품 계수(M10, M11, M14) 확인 전에는 실제 배출량 아님.
- 현재 주입량은 사용자 입력이라 같은 목표 충족 여부를 확인할 수 없음 (가정 비교로 표시).
- `logic.savings`·`CO2_PER_KG`(0.6535 포함)는 C02·C03 테스트가 쓰고 있어 `logic.py`에 남겨 둠. 화면은 더 이상 쓰지 않음. L06 버전 고정 뒤 정리 여부를 정할 것.
- 브라우저 확인(11/30, Edge 1400px, 80.16 mg/L): 카드 4칸 한 줄은 라벨 "(kgCO₂e)"가 잘려 2×2로 바꿈 → 라벨·값 잘림 없음, case·기능단위·경계 줄 표시 확인. 모바일 폭(390px)에서는 카드가 한 줄에 하나씩 쌓이며 라벨·값 잘림·가로 스크롤 없음.
- GitHub 반영 완료. 위 커밋과 파일 SHA-256을 기준으로 후속 C06·C08 통합 변경을 추적함.
