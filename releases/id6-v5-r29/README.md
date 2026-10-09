# ID6 v5 r29 — CAN 진단 보강 / 로깅 시간 제한 수정

CAN 업데이트0% 및 조도 기반 즉시 전환은 아직 해결되지 않았다.
기존 UI/차량 선택/밝기/화면끄기는 유지한다. 새 CAN/MCU firmware는 포함하지 않는다.

설정 진단 시작 → 판매자 원본으로 CAN 업데이트1회 → 약15초 대기 →
라이트 전환 → 수집 종료/USB 내보내기를 사용한다. 2580을 요구하지 않는다.
기기 시각 변경에 영향받지 않는 최대600초, RX/events 각각4MiB,
현재/직전 세션만 유지한다. 새 최종 UART 버퍼와 승인 처리 분기 기록 포함.
UART write 성공과 실제 CAN 칩 승인/flash 성공은 다르다.

설치용 UI-ID6-r29.img:20,398,652bytes, 제한 대비290,816bytes 여유.
SHA256:377aede402de02e795fad05ffa5f37147a5dde7fdab8b688b7b9e386606ccff7.
Linux kernel/full-tree 및 최종2,145파일 hash검증 성공; 실기 적용은 별도이다.
원문 장치 로그/개인정보/VM암호는 배포하지 않는다. 자동 flash 없음.

다른 PC: codex/id6-r29-release-20261009 또는 id6-v5-r29.
docs/HANDOFF.md → docs/id6-r29-can-handshake-and-clock.md에서 재개.
