# E03 공동 산출물 통합본 v1.1 | 2026-11-30

11/30 제출 패키지의 원본 manifest 및 verify_E03.py는 원본 ZIP 전용임. 승인된 내부 저장소의 원본 ZIP 전체는 이번 검토에서 미검증임. 12/5 공지가 추가된 공개 파일은 scripts/verify_e03_public.py로 검증함. M04의 과거 pending 기록은 당시 상태이며 현행 E02는 confirmed_partial임.

> **12/5 후속 현황:** 당시 C06 인계·검토 범위는 이력으로 유지함. 현행 E04 검산 및 [C06 완료 요약](../../C/C06/README.md)을 함께 참조함. C06 449건·FAIL 0은 제출 보고값이며 내부 실행 재현을 뜻하지 않음. 선택적 서명·미확보 입력·실측 절감 미검증은 유지함.

제출: BTS 카카오톡 단체방. C06 허재영 인계용. 공통 report_id `BTS-E03-DEMO-20261129-001`. 연구용 보조 증빙 예시이며 공식 인증/신고서 또는 현장 감축 실적 아님.

## 읽는 순서 및 파일
- `E03_integrated_report.pdf`: 01(2p) → 02(5p) → 03(2p) 합본. 개별 문서 버전 01 v0.1, 02 v0.3, 03 v1.0 유지. 3종 개별 PDF와 DOCX 포함. v1.1은 인계 데이터 및 명세 정정이므로 PDF/DOCX 내용·버전은 변경하지 않음.
- `framework_comparison.xlsx`, `reliability_technology.xlsx`: 제도별 비교 및 신뢰성 기술 검토.
- `E03_탄소증빙_데이터대응표_C06.xlsx`: 현행 C06용 수정 사본. 수현 v0.3 원본 `E03_탄소증빙_데이터대응표.xlsx`의 단위 변환!B12 #NAME? 오류를 텍스트로 정정(kgCO2e/kWh, 수치 동일); 원본은 이력 전용으로 보존. `received_evidence_mapping.xlsx`는 이전 수령 원본(이력 전용; 기존 F11 오기 포함, 개발에 사용 금지).
- `02_calculation_annex.json` / `.csv`: 관측 비교쌍 1개 + 가정 비교쌍 4개, 총 10행. 수현 v0.3 원본이며 이력·계산 검산용으로 유지. 현행 앱 인계 예시는 `C06_example_payload.json`을 사용. CSV 비교쌍의 값은 역할별 두 행에 반복되므로 합산 금지.
- `C06_report_fields.csv`: 통합 제안 137개 필드. 자료형·부분합·확인 메타데이터·상태 연결 보완. json_path 열은 실제 예시 경로(조건 역할 및 시나리오별)를 표시함. 이 표를 현행 인계 명세로 사용하되 앱 실제 스키마 검증/개발자 합의는 C06에서 수행.
- `example_observations.csv`: 관측 예시. `README_02.md`, `manifest_02.json`: 수현 원본 인계 기록. `provenance/`: 선우 v0.2 원본 README/필드/manifest 이력(현행 아님). 루트 `manifest.json`: 통합본 검증 기준.
- `integration_review.md`: v1.0 당시 검토 기록. `final_audit_v1.1.md`: 이번 최종 수정 및 재검증 결과. `verify_E03.py`: 재현 가능한 패키지 검증 스크립트.
- `C06_example_payload.json`: 현행 구현용 정정 예시, 원본 02 계산값 유지. 로컬 경로는 E03 루트 기준. 원본 02 JSON의 과거 참조 경로를 현행 앱에 그대로 사용하지 말 것.
- **현행 개발 입력:** C06_example_payload.json, C06_report_fields.csv, E03_탄소증빙_데이터대응표_C06.xlsx. 원본 XLSX의 #NAME? 오류는 이력에만 남아 있음. CSV는 JSON의 평탄화된 계산 부분집합으로 전체 구조를 재구성할 수 없음.

## 공통 비교 조건
|항목|기준|추천|
|---|---|---|
|조건 ID|Eonyang_pH5_D80|Eonyang_pH5_D40|
|원본 행|15|9|
|목표/실측 pH|5 / 5.04|5 / 5.13|
|초기/5분/30분 탁도 NTU|35 / 1.2 / 0.5|33.3 / 2.1 / 1.9|
|기록상 dose mg/L|80.16|40.20|
|시약 질량 mg/Jar|40.08|20.10|
|처리량 L/Jar|0.5|0.5|

목표는 언양 목표 pH 5, 30분 잔류 탁도 ≤2 NTU(가상 설정). 이 범위 내 최소 관측 dose 선정, D80은 비교용 관측값. 기능단위는 동일 목표를 충족하는 폐수 1 m³, 단일 Jar Q_m3=0.0005; V_m3와 구분. 기록상 dose 감소 49.85%는 활성 FeCl3/탄소 감소율 아님. 초기 탁도 차이 및 단일 관측으로 동등 성능·현장 효과 미입증.

## C06 필수 구현 규칙
- 관측: `energy_results.baseline/recommended/comparison`; 가정: `energy_results.scenarios[]`의 별도 baseline/recommended/comparison 객체. `report_id + comparison_id + comparison_role`로 행 연결, scenario_id는 가정 구분. `chemical_mass_kg`는 약품별 레코드 배열, `factor_ids`, `factor_value`, `factor_status`, `item_status`는 매핑 객체. `observed_or_predicted`는 provenance이며 item_status와 별개.
- 포함 경계: 교반, 확인된 응집 펌프, FeCl3·HCl·NaOH 제조. 보조제 미사용 확인 0. 운송·슬러지·후속처리·직접 CH4/N2O·건설 제외. 펌프 미확인, 산염기 개별 부피 미기록, 제품 계수 및 실제 전력 미확보: 전체 전력·탄소 합계/원단위/감축량 null. missing/excluded를 0으로 치환 금지.
- 6구 및 6개 동시 사용, HCl/NaOH 1 M, 보조제 미사용은 11/30 수현 제출물의 담당자 확인 기록. 30 W 정격·범위·모델·실제 소비전력은 미확인; 전체 30 W 일정 소비와 6개 균등배분은 가정. E03_USER_20261130은 로컬 ID. E02 M04 및 관련 입력 주석은 후속 승인 갱신 대상으로 남김.
- 4개 가정 부분합(교반+FeCl3)은 전체 배출량이 아님. 0.37–1.76%는 부분합 차이율. 전체 delta 및 전력등가량 null. 가정 교반 차이만 0. `C_partial_per_m3`와 CSV `C_partial_kgCO2e_per_m3`를 매핑. 02 원본 JSON은 그대로 보존하고 현행 구현용 JSON은 C06_example_payload.json 사용.
- 실제 앱 생성 시 timestamp·app_commit·원자료 버전·계수·원응답·변경 이력 보존. 예시의 null은 미실행 상태. SHA-256과 재계산 우선, 전자서명/TSA는 조건부. 외부 검증 미실시.

## 후속 확인 및 범위
C06 개발자는 입력·누락 처리·계수·PDF/CSV/JSON 일치 및 실제 출력 테스트. E04는 별도 계산 검산. 임수현/허재영 공동 승인 및 실제 앱 검증 미확인. GitHub 최신 파일의 관련 행과 ID는 대조했으나 원본 바이트 SHA-256, 실험 원본 Excel, ISO 유료 전문 및 공식 포털 전체 검증은 미실시. GitHub 자체는 수정하지 않음.

근거: https://github.com/2026neuraldata/2026-BTS-Research/blob/main/docs/PDF_EVIDENCE_SPEC.md
