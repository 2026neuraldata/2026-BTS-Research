# P04 · 웹 점검 자료 색인

[5분 발표·3분 질의응답](README.md) · [개인별 장비](README.md#개인별-장비) · [발표 구성안 PDF](BTS_Demo_Plan_20261224.pdf) · [오프라인 화면 PDF](evidence/00_Demo_Screens.pdf) · [사전 점검](review/README.md)

**12/24 18:34–18:58 KST**에 접속한 시연용 웹에서 추천 8회, 직접 질문 8회, 시설 검색 6회, 보고서 생성 4회를 확인함. 아래 자료는 고정된 실험 예시로 발표를 준비한 기록임. 아래 원본의 배포 관련 안내는 당시 기록임. 현행 순서는 [C10](../../../docs/tasks/C10.md)·[C11](../../../docs/tasks/C11.md)을 따름.

## 발표에 사용할 자료

| 자료 | 확인할 내용 |
|---|---|
| [발표 구성안 6쪽](BTS_Demo_Plan_20261224.pdf) | ① 5분 순서 ② 두 목표의 실측 ③ 질문과 인용 ④ 응답시간 ⑤ 질의응답 ⑥ 추가 기능과 검수 |
| [화면 전환용 PDF 9쪽](evidence/00_Demo_Screens.pdf) | 1–7쪽은 입력·추천·그래프·문헌·비용·운전 판단·목표 변경, 8–9쪽은 추가 질문용임. 저장 후 하단 메뉴로 이동 가능함 |
| [복사용 질문 3개](evidence/00_questions.txt) | 본 발표는 Q8, 질문에 따라 Q6·Q7 사용 가능함 |
| [추천 기록 8건](evidence/logs/01_recommendation.csv) · [직접 질문 8건](evidence/logs/02_questions.csv) | 입력 순서와 조건·결과·성공 여부를 기록함. Q1–Q4는 질문 요지, Q5–Q8은 실제 입력임 |
| [기능별 측정 13항목](evidence/logs/03_timings.csv) | 표본 수·평균·범위·개별 시간·제외 기준을 수록함 |
| [Jar Test 24행](evidence/data/04_JarTest.csv) · [E05 6행](evidence/data/05_E05.csv) | 두 처리장 실험과 언양 목표 2개 × 제조 경로 3개의 비용·배출 차이를 확인함 |
| [당시 안내문](evidence/00_README.txt) · [분석 시점 출처 10개](evidence/links.txt) | 당시 파일 사용법과 분석에 참조한 GitHub 버전을 보존함. 현행 장비 배분은 [P04](README.md#개인별-장비)를 따름 |

## 응답시간과 시연 순서

| 측정 구간 | 실측 횟수 | 평균 | 발표에 반영한 내용 |
|---|---:|---:|---|
| 추천 → 언양 실험 수치 표시 | 3 | 0.77초 | 목표를 바꾼 뒤 실측값과 후보부터 확인함 |
| 직접 질문 → 답변 본문 | 4 | 11.87초 | Q8 한 건을 사용함. Q8 자체는 12.93초였음 |
| 추천 → 언양 자동 문헌 대기 종료 | 3 | 91.40초 | 기본 입력은 발표 시작 전 조회해 둠 |
| 추천 → 전체 자동 문헌 대기 종료 | 5 | 98.72초 | 보류·두 지역 사례를 포함함. 답변을 기다리며 포스터를 설명함 |
| 시설 검색 → 상세 제목 | 6 | 0.75초 | 지도 타일 로딩을 제외함. 심화 체험에 활용함 |
| 보고서 생성 → PDF 활성화 | 4 | 0.77초 | 문헌 조회 종료 후 측정함. 기본 사례 보고서를 미리 열어 둠 |

- 로그인된 한 환경에서 브라우저 조작·화면 표시를 포함해 계측함. 타이핑·발표 시간은 제외함. 발표 300초와 질의응답 180초는 계획 분량임.
- 자동 문헌 조회는 7/8 성공함. T1 시간 초과와 종료 구간만 확인한 A1·G1을 평균에서 제외함. 직접 질문은 8/8 응답을 확인했고 본문 표시를 연속 계측한 Q5–Q8만 평균에 포함함.
- 시설 주소 안내, 메뉴 이동, 근거 열기, PDF·ZIP 저장과 두 단일 관측값도 [전체 측정표](evidence/logs/03_timings.csv)에 포함함. 동시 접속 성능과 현장 응답시간은 미확인임.

## 시연 화면 38장

| 장면 | 저장한 화면 |
|---|---|
| 언양 3 NTU | [기본 입력](screens/start3.jpg) · [A1 추천](screens/A1card.jpg) · [그래프](screens/A1chart.jpg) · [비용·제조 배출](screens/A1cost.jpg) · [A2 운전 판단](screens/A2decision.jpg) |
| 기본값 복귀와 근거 | [A3 대기](screens/A3waiting.jpg) · [완료](screens/A3finish.jpg) · [주입량 근거](screens/evidenceDose.jpg) · [pH 근거](screens/evidencePH.jpg) |
| 언양 1.5 NTU | [목표 변경](screens/tight.jpg) · [T2 추천](screens/T2card.jpg) · [그래프](screens/T2chart.jpg) · [비용 증가](screens/T2cost.jpg) · [보고서](screens/T2report.jpg) |
| 질문별 응답 | [Q1](screens/Q1.jpg) · [Q2](screens/Q2.jpg) · [Q3](screens/Q3.jpg) · [Q5](screens/Q5.jpg) · [Q6](screens/Q6.jpg) · [Q7](screens/Q7.jpg) · [근거 펼침](screens/Qcite.jpg) |
| Q8 문헌과 자체 실험 | [응답](screens/Q8.jpg) · [인용](screens/Q8cite.jpg) · [본문](screens/Q8clean.jpg) · [근거 목록](screens/Q8proof.jpg) · [질문 대조](screens/Q8review.jpg) · [출처 확인](screens/Q8sources.jpg) |
| 시설 조회 | [화면 이동](screens/facility.jpg) · [언양](screens/EonyangSearch.jpg) · [굴화](screens/GulhwaSearch.jpg) |
| 굴화 60 NTU | [G1 추천](screens/G1card.jpg) · [그래프](screens/G1chart.jpg) · [조회 완료](screens/G1finished.jpg) |
| 언양 100 NTU | [O1 보류 직후](screens/O1warn.jpg) · [조회 종료 후](screens/O1settled.jpg) |
| 두 지역 · 가상 원수 44 NTU | [X1 통합 40.2 mg/L](screens/X1compare.jpg) · [공통 80.16 mg/L](screens/X1common.jpg) · [최종 표시](screens/X1finish.jpg) |

Q4의 개별 캡처는 저장본에서 확인되지 않음. [질문 기록](evidence/logs/02_questions.csv)에 요지·본문 확인 결과와 검색 표시 종료 관측값 10.833초가 있음. 해당 값은 답변 본문 표시시간 평균에서 제외함.

## 웹에서 생성한 보고서 4건

각 보고서의 내보내기 폴더에는 PDF, 결과 JSON, 산식 CSV, 출처 CSV, 파일별 해시 목록이 있음. 보고서 파일명에 표시된 시각은 발급 서버 기준임.

| 회차 | 조건과 확인 목적 | PDF | 내보내기 파일 5개 |
|---|---|---|---|
| A2 | 목표 3 NTU · 현재 조건 유지 선택 | [운전 판단](evidence/reports/A2_3NTU_decision/app_output.pdf) | [A2 전체](evidence/reports/A2_3NTU_decision/BTS-C06-20261224-185036-70d076/) |
| A1 | 목표 3 NTU · 운전 판단 미선택 | [기본 사례](evidence/reports/A1_3NTU/app_output.pdf) | [A1 전체](evidence/reports/A1_3NTU/BTS-C06-20261224-183928-70d076/) |
| T2 | 목표 1.5 NTU · 문헌 조회 성공 | [목표 변경](evidence/reports/T2_1.5NTU/app_output.pdf) | [T2 전체](evidence/reports/T2_1.5NTU/BTS-C06-20261224-184626-23a330/) |
| T1 | 목표 1.5 NTU · 문헌 조회 시간 초과 | [실패 기록](evidence/reports/T1_1.5NTU_timeout/app_output.pdf) | [T1 전체](evidence/reports/T1_1.5NTU_timeout/BTS-C06-20261224-183751-23a330/) |

## 대조한 연구 자료와 후속 확인

- **연구**　[전시 포스터](../P03/) · [D02 원자료](../../D/D02/jar_conditions.csv) · [추천 규칙](../../C/C04/app/logic.py) · [평가 결과](../../L/L06/RESULTS.md) · [E05 계수표](../../E/E05/incopa_2023_factors.csv) · [포스터 대조표](../../E/E05/reference/poster_comparison.csv)
- **행사**　[심사 기준](../../../docs/FINAL_EVENT.md) · [시연 절차](../../../docs/DEMO.md) · [장비 안내](../../../docs/MONITOR.md) · [실기기 점검표](../../../templates/demo_check.csv)
- **웹 반영 후 최종 점검**　[사전 오류 점검 보고서와 원본 화면 16장](review/README.md) · [C10 E05 반영](../../../docs/tasks/C10.md) · [C11 기존 3건·추가 2건](../../../docs/tasks/C11.md) · [G07 실제 기기 시험](../../../docs/tasks/G07.md). 허재영이 웹사이트에 반영한 후 김선우가 최종 점검함.
- **보존 방식**　[공개 저장소 기준](../../../docs/DOCUMENT_CONTROL.md)에 따라 시연 증빙 ZIP 1개와 앱 출력 ZIP 9개를 풀어 수록함. [원본 경로·크기·SHA-256 대조표](archives.csv)에 증빙 17항목과 앱 보고서 9건의 45항목을 연결함. 표에서 ZIP에 해당하는 행은 같은 이름의 묶음으로 이어짐. [파일별 확인 목록](SHA256SUMS)에서 공개본을 대조할 수 있음.

**재검산**　저장소 루트에서 `python3 deliverables/P/P04/verify.py`를 실행하면 [검산 코드](verify.py)가 파일 해시, 앱 보고서 9건, D02 후보 선택, E05 시나리오와 응답시간 집계를 확인함. 서버나 API 접속 없이 저장된 자료만 검사함.
