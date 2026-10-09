# r30 — 보관 MCU/CAN 분석 및 수동 관찰 로그

2026-10-09. CAN 업데이트0%와 조도 기반 즉시 전환은 미해결이다.
기존 UI3+3/28차종/저장·재부팅/색상 제거/밝기38..100/화면끄기는 유지한다.
MCU/CAN 펌웨어 교체, 승인 우회, 임의 reset/GPIO 또는 자동 flash는 하지 않는다.

## 보관 파일로 확인한 것

MCU payload는0x08004000, CAN payload는0x08002000에 링크되어 있다.
앱의 AA55 0005 4C 10 04 00 9B를 보관 MCU가 내부 USART3의
AA55 0003 50 01 AC로 중계한다. CAN application은 이를 받고
0x08001800에A5 진입표시를 기록하고 재시작 경로로 간다.

보관 MCU 내부 응답 변환은 E0/01→DE10/04/00 승인,
E0/00→DE10/04/01 거절이다. 실제 변환 코드를 오프라인 실행해 확인했다.
이 MCE에는 CAN bootloader가 없으며 현재 MCU0_00_94가 보관본과 같다는 근거도 없다.
시험의 주입 버퍼/mock은 물리 송신 또는 현재 기기의 중계 성공 증거가 아니다.

2024~2026 앱5버전의 시작 wire와 승인 조건은 동일하다.
구형 방식으로 바꾸거나 버전 체크를 없애면0%가 해결된다는 근거가 없다.
판매자 CAN URL은 실제로322MB PDF ZIP이며 유효한 신규 CAN 파일은 확보하지 못했다.
상세는 can-mcu-relay-audit-2026-10-09.md 및 can-update-version-comparison-2026-10-09.md.

## 기기에서 수집

설정 → 진단 로그 시작 → 판매자 원본으로 CAN 업데이트1회 → 약15초 대기 →
라이트 스위치 전환 → 수집 종료/USB 내보내기. 2580 입력을 요구하지 않는다.
기존 원시 RX/events/APP/상태 파일에 can-update-summary.txt를 추가한다.
수집 최대600초(monotonic), RX/events 각각4MiB, 현재/직전 세션만 유지한다.

요약에는 세션 시작 시각, 시작 요청, 최종 wire 버퍼, channel5 정상 RX,
checksum/length 오류, 남은 partial bytes, 승인/거절/최근 status,
기타 DE, metadata/block/version 응답, 요약 및 event 누락/잘림을 기록한다.
분할 프레임을 재조립하고 checksum 확인 후 집계한다. 버퍼는4096bytes 고정이다.
경합 중 관찰은 버리고 누락을 집계하여 앱 동작을 막지 않는다.

WIRE는 write 전 버퍼로서 물리 송신 증거가 아니다. 실제 write 결과는 events에서 본다.
DE00/00은 승인 아님. DE13은 version 메시지이며 flash 완료 증거가 아니다.
MCU 내부 E0는 앱 선로에 직접 나타나지 않는다.
승인 없음만으로 MCU 중계 실패와 CAN bootloader 무응답을 구별할 수 없다.
요약은 편의용이며 raw events가 최종 근거이다.

## 검증과 한계

Ubuntu native mock: 분할 승인/거절/오류 checksum/DE00 및 USB summary export 검사.
379개 build 시험, 별도52개 MCU/구형 비교/OTA 서버/분석 시험 통과.
Linux mksquashfs xz128KiB → readonly kernel/full-tree 비교 → zkfw wrap →
최종 extraction 모든 hash 비교. 상세 manifest 및 releases/id6-v5-r30/verification.json.
기기에서 새 요약 export가 성공하는지는 설치 후 확인해야 한다.
raw 장치 로그/개인정보/VM암호는 GitHub에 올리지 않는다.

다른 PC는 codex/id6-r30-release-20261009 또는 id6-v5-r30에서 HANDOFF부터 읽는다.
