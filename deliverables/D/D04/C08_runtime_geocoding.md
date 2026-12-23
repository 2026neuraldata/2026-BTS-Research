# C08 실시간 지오코딩 인계 — D04 v1.1

11/30 D04 인계 기록. 실시간 API·앱 시험 0건, 수용시험 22개 not_run 및 GitHub 변경 여부는 당시 범위임. 이 문서의 C08은 12/23부터 [C07 시설 지도](../../C/C07/README.md)로 변경됨. 구현 및 수용시험 결과는 해당 링크 참조.

## 1. 완료 범위
D04 목록 4,556/4,556건, 원본 17개 시도 분류. 기존 사전 좌표 전수 구축 방안 대신 사용자 선택 시 주소를 변환하는 방식으로 인계함. 지도에서 모든 시설의 정확한 위치를 검증했다는 뜻이 아님. 사전 좌표 0건, API 실호출 0건, 실제 C08 실행 검증 0건. 시설 목록과 지도는 독립 표시하며 지도 실패 시설도 삭제하지 않음.

## 2. 데이터와 화면 흐름
1. `facility_inventory.csv` 전체를 목록/검색 DB로 사용. `facility_id` 기준으로 `geocoding_registry.csv`와 1:1 연결. 17개 원문 지역 분류는 소재지나 처리구역 경계가 아님.
2. 지역 선택 시 해당 지역의 목록을 표시하고, 현재 페이지 또는 선택한 시설에 대해서만 API 요청. 최초 페이지 크기 20건, 동시 요청 최대 3건을 개발 기본 제안으로 설정(실제 쿼터/부하에 따라 조정). 전국 4,556건 일괄 요청 금지. 페이지 변경 시 이전 응답 무시 또는 취소. 동일 주소를 공유해도 시설 ID를 병합하지 않음.
3. 사전 검토 플래그가 없는 4,368건은 요청 대상 후보, 성공·정확성 보장 아님. 188건은 주소 미기록 5, 숫자 미포함 142, 동일 주소 공유 63의 합집합(중복 포함). 자동 요청·자동 후보점 표시 제외. 숫자 존재 여부는 단순 휴리스틱이며 완전한 주소 검증 아님. 주소 누락 중 후보 2개는 원본과 분리, 수동 확인 전 사용하지 않음. 언양/굴화의 대체 주소도 같은 규칙 적용.
4. API 제공자 선택은 C08 담당. 예: 카카오 Local 주소 API GET `https://dapi.kakao.com/v2/local/search/address.json`, `query` 및 `analyze_type=exact` 사용 가능. 서버에서 REST API 키 설정, 브라우저/CSV/로그/GitHub에 비밀키 기록 금지. 응답의 x=경도, y=위도. 실제 이용권한·쿼터·지도 SDK와의 조합·저장/재배포 조건은 담당자가 확인. 기본값은 현재 표시 세션 내 처리, 영구 저장·공개 배포 없음. 제공자 정책이 세션 저장도 제한하면 해당 정책 우선. 공식 문서: https://developers.kakao.com/docs/ko/local/dev-guide 및 https://developers.kakao.com/docs/ko/getting-started/quota .
5. 상세 주소와 응답 주소를 대조. 주소 일치·유일 결과·유한 좌표·국내 광역 범위 검사 후에도 **주소 기반 위치 후보(시설 위치 미검증)** 로만 표시. 동·리·시군구 대표점, 근사 결과, 복수 후보, 자료 불충분, 주소 불일치, 범위 오류는 후보점으로 자동 표시하지 않음. 주소 정규화는 보수적으로 공백/유니코드만 처리. 주소 체계 차이로 실패하면 수동 검토. 공식 시설 좌표 또는 부지/시설명·주소 대조 근거를 별도 확보한 경우만 `facility_verified` 상태 허용. 검증되지 않은 좌표를 Jar 채수점 또는 실제 하수 유입구역으로 표현 금지.
6. 실패 상태/오류 메시지 표시: `not_requested`, `pending`, `manual_review_required`, `no_match`, `ambiguous`, `address_mismatch`, `invalid_coordinate`, `provider_error`, `address_candidate`, `facility_verified`. 지도에 표시할 좌표는 `address_candidate` 또는 별도 검증된 `facility_verified`만. 나머지는 null. API 오류 및 쿼터 초과 시 목록을 계속 사용하고 제한 재시도(429는 Retry-After 및 제공자 규칙 우선), 성공 건수로 오인 금지. API 제공자 실패 시 무제한 재시도 금지.

## 3. 런타임 결과 계약 (메모리/세션; 데이터 파일 덮어쓰기 금지)
`facility_id`, `status`, `latitude`, `longitude`, `crs`(EPSG:4326), `provider`, `query_address`, `matched_address`, `checked_at`(ISO 8601), `precision`(address_candidate/unknown 또는 근거 기반), `facility_location_verified`(boolean), `verification_evidence`(실제 시설 검증 시 필수), `reason`. 결과가 없는 필드는 null. 제공자 API 응답 전체나 좌표 영구 저장은 허용 여부 확인 전 하지 않음. 요청을 보낸 시설 수/후보점 수/시설 검증점 수/실패·수동검토·대기 수를 별도 집계. 주소 후보점을 검증점으로 계산 금지. `runtime_geocoding_policy.py`는 보수적인 응답 판정 예시(외부 API 호출 없음); 실제 어댑터 및 지도 기능은 C08 범위.

## 4. 연구 및 평가 환경 분리
D03 연구 패널은 언양/굴화 2개만 `lab_site_links.csv`로 연결. 시설 보고 수질은 실제 Jar 초기 수질로 간주 금지; pH/NTU는 미확보, 전국 응집 추천/예측은 not_run/not_validated. 기존 C02 범위 유지. 운영 자료를 평가 B/C 후보 환경에 추가하지 않음. C08 담당자는 `c08_acceptance_tests.csv` 22개 실행 및 결과, commit/hash, 기존 기능 회귀시험을 남겨야 함. D04 목록/인계 자료 완료와 C08 실시간 지도 검증 완료는 별도임.
