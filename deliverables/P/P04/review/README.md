# 12/24 사전 점검 · 응집 전문 LLM

[발표 자료](../README.md) · [시연 증빙](../EVIDENCE.md) · [사전 검토 보고서 5쪽](BTS_LLM_Review_20261224.pdf)

발표 순서를 정하기 전에 시험한 웹의 추천·문헌·보고서·비용 표시를 대조한 기록임. 시연용 입력과 소요 시간은 [후속 웹 점검](../EVIDENCE.md)에서 다시 측정함. 두 차례의 표본을 합산하지 않음.

## 확인한 문제와 현재 담당 업무

| 확인 항목 | 당시 근거 | 후속 업무 |
|---|---|---|
| INCOPA 2023 계수와 문헌 응답 | [언양 기준 화면](screens/39k.jpg) · [문헌 응답](screens/literature.jpg) · [근거 목록](screens/chatrefs.jpg) · [2014년 자료 인용](screens/2014.jpg) · [누락 항목](screens/omissions.jpg) | [C10](../../../../docs/tasks/C10.md)에서 [E05](../../../E/E05/)의 제조 경로 3개, 계산 정밀도와 문헌 출처를 대조함 |
| 굴화 경계의 추천 차이 | [58.00](screens/gh58g42.jpg) · [58.01](screens/gh5801g42.jpg) · [47.00](screens/gh47g75.jpg) · [47.01](screens/gh4701g75.jpg) · [목표 3 NTU 비교](screens/58NTU.jpg) | [C11 ①](../../../C/C11/01-dose.md)에서 원수 탁도 경계 포함 여부와 최소 충족 주입량을 확인함 |
| 지난 결과와 PDF 노출 | [이전 보고서](screens/priorreport.jpg) · [직전 파일 대조](#사전-점검-보고서) | [C11 ②](../../../C/C11/02-report.md)에서 입력 변경·재계산·보류 중 결과를 확인함 |
| 변화율 표시 | [60 → 60.3 mg/L](screens/increase.jpg) · [기준 0 mg/L](screens/infinity.jpg) | [C11 ③](../../../C/C11/03-rate.md)에서 +0.5%와 기준 0의 표시를 확인함 |
| 부가 기능과 대기 | [문헌 시간 초과](screens/timeout.jpg) · [시설 조회 대기](screens/facLoading.jpg) · [기본 추천](screens/ref.jpg) | [시연 계측](../evidence/logs/03_timings.csv)과 [G07](../../../../docs/tasks/G07.md) 참고용임. 응답 지연만으로 화면을 전환하지 않음 |

## 사전 점검 보고서

| 발급 시각 | 앱 출력 5개씩 | 확인 내용 |
|---|---|---|
| 17:42:48 | [기본 조건](reports/BTS-C06-20261224-174248-70d076/) | 3 NTU · 자동 문헌 조회 실패 |
| 17:47:18 | [목표 강화](reports/BTS-C06-20261224-174718-23a330/) | 1.5 NTU · 자동 문헌 조회 실패 |
| 17:52:30 | [기본 조건 복귀](reports/BTS-C06-20261224-175230-70d076/) | 3 NTU · 자동 문헌 조회 성공 |
| 17:57:52 | [기준값 0](reports/BTS-C06-20261224-175752-64a953/) | 비교 주입량이 0일 때의 비용·변화율 |
| 18:01:41 | [최종 대조](reports/BTS-C06-20261224-180141-70d076/) | 3 NTU · 자동 문헌 조회 성공 |

**직접 내려받은 PDF 4개**　[기본 보고서](reports/ppdf.pdf)와 [1.5 NTU로 변경 직후](reports/prior.pdf)가 같은 파일임. [3 NTU로 복귀 직후](reports/prior15.pdf)는 17:47:18, [100 NTU 추천 보류 중](reports/priorHold.pdf)은 17:52:30 보고서와 각각 일치함. [해시 대조](../SHA256SUMS)로 확인 가능함.

사전 보고서의 작업 구분은 작성 시점 기준임. 현재 E05 반영은 C10, 오류 3건은 C11에서 검수함. 공개용 PDF의 3쪽에서 개인 보관함·드라이브 링크 두 개를 [G05 제출 기록](../../../../docs/tasks/G05.md)과 [P03 전시본 안내](../../P03/README.md)로 교체함. 본문과 화면은 유지함.
