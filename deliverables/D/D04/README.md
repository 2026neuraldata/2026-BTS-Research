# D04 v1.1 — 전국 시설 자료 및 C08 인계 (2026-11-30)

11/30 D04 인계 기록. 실시간 API·앱 시험 0건, 수용시험 22개 not_run 및 GitHub 변경 여부는 당시 범위임. 이 문서의 C08은 12/23부터 [C07 시설 지도](../../C/C07/README.md)로 변경됨. 구현 및 수용시험 결과는 해당 링크 참조.

**전국 원본 수령 및 목록 구축 완료.** 한국환경공단 제공 CSV 4,556행, 60열, 원문 시도 17개 분류. 원본 파일명 기준 2025-12-31, 포털 등록·수정일 2026-09-10, 포털 시간범위 2015–2024의 불일치를 별도 기록함. 수질 측정연도 및 집계기간은 미확정. 현재 운영 시설 전수 또는 실시간 수치로 해석 금지.

- `facility_inventory.csv`: 현행 운영용 시설 목록; 원본 4,556행 전부, 1행=원본 레코드. 국가 공식 ID 아님.
- `facility_sources.csv`, `data_dictionary.csv`, `source_mapping.json`: 출처 및 변수 매핑. `source/national_original.csv`: 첨부 원본 그대로 보존. `source_column_profile.csv`: 원문 공란/문자열 0 건수.
- `coverage_by_region.csv`, `coverage_summary.json`, `quality_issues.csv`: 원문 시도별 확보 범위와 경고.
- `lab_site_links.csv`, `regional_facility_comparison.csv`, `source/D03_*.csv`: 연구지역과 시설 보고값을 분리 연결. 실제 채수점 미검증.
- 과거 `D04_v0.9_partial.zip`은 현행 전국 목록과 합산·자동 병합하면 안 되는 대체 전 자료이므로 공개 저장소에서 제외함.
- `regional_prediction_notes.md`: C08 UI 정책 및 예측 입력/모델/검증 범위. `c08_acceptance_tests.csv`: 예정 시험 22건, 실행 결과 아님.
- `verify_D04.py`: 내부 검증 및 원본/ D03 대조. `manifest.json`: 자신을 제외한 파일 SHA-256.

## 사용 규칙
UTF-8 BOM CSV. 공란=null, 보고된 0은 그대로 보존하고 실제 0/미기록 여부 미확정. 원본에 좌표·pH·탁도 없음. BOD·TOC·SS·T-N·T-P는 공식 보고값이지만 독립 측정/실시간 자료 아님. 단위: 현재 포털 컬럼의 단위 공란. 과거 자료 설명의 m³/day 및 통상 mg/L를 잠정 스키마명으로 사용하되 단위/집계기간 확정 전 계산 또는 단위 변환에 사용 금지. `*_mg_L`, `*_m3_day`의 접미사는 확정된 현재 릴리스 단위를 보증하지 않음. `water_quality_unit`, `flow_unit_status`, `capacity_unit`을 반드시 함께 표기. CO2 원문 수치의 단위/경계 미확인; E03 감축량과 연결 금지.

주소 후보 4,551건, 좌표 검증 0건, 5개 주소 공란. C08에서 지역·페이지 또는 시설 선택 시 실시간 주소 변환을 수행하는 인계 규격으로 변경. `geocoding_registry.csv` 전체 4,556행과 `C08_runtime_geocoding.md`를 활용. 상세주소의 유일한 정확 매칭은 주소 기반 후보점(시설 위치 미검증)으로 표시 가능; 검증된 시설점과 구분. 188건은 자동 변환 제외 및 수동 검토(중복 포함 합집합), 4,368건은 요청 후보이며 성공 보장 아님. 원문 시도 분류는 소재지와 다를 수 있음(예: 난지). 모든 시설의 목록·검색은 가능하도록 설계. 실시간 API 및 앱 검증은 미실시. 처리구역 경계 및 실제 원수 공간 범위 미확보.

C08 운영 자료 전용. 평가 B/C 후보 환경에 신규 자료 제공 금지. D03 v1.1 관측 및 기존 결과는 변경하지 않음. D03 재검토 결과는 `D03_compatibility_review.md` 참조. 제출은 BTS 카카오톡 단체방. GitHub 변경 없음.

## 검증 실행
`python verify_D04.py` — 전체 원본과 inventory의 매핑 필드 전수대조, 행/열·ID·참조·지역 집계·품질 플래그·D03 요약·manifest 검사.
`python verify_D04.py --original /path/original.csv --d03 /path/D03_20261130_v1.1.zip` — 첨부 원본과 D03 ZIP 해시 및 4개 CSV 바이트 비교 추가.
검증 결과는 데이터 이관 무결성을 뜻하며 시설 실제 운영상태, 수질 측정 정의, 원수 예측 또는 C08 실앱 검증을 보증하지 않음.
