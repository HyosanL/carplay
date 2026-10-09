# ID6 v5 r30 — MCU/CAN 분석 및 앱 CAN 요약 로그

CAN 업데이트0% 및 조도 기반 즉시 전환은 아직 미해결이다.
보관 MCU의 중계 및 응답 변환 코드를 실행 시험으로 확인하고,
앱의 기존 진단 로그에 can-update-summary.txt를 추가했다.
MCU/CAN 펌웨어 또는 승인 조건은 변경하지 않았다.
기존 UI/차량 선택/밝기/화면끄기는 그대로 유지한다.

설정 진단 시작 → 판매자 원본 CAN 업데이트1회 → 약15초 대기 →
라이트 전환 → 수집 종료/USB 내보내기. 2580은 필요 없다.
새 요약에 요청/WIRE/RX/승인/거절/후속 응답/누락을 집계하며 원시 로그도 유지한다.
최대600초, RX/events 각각4MiB, 현재/직전 세션만 유지한다.
내부 MCU↔CAN UART는 앱에서 볼 수 없고, write 성공은 CAN 승인과 다르다.

설치용 UI-ID6-r30.img:20,398,652bytes, 제한 대비290,816bytes 여유.
SHA256:de542857e4d8f3349381001cc2772ec3535be675bd78bb8eeb35a114b19adb4b.
Ubuntu ARM/native mock,379개 build 시험 및 별도52개 분석 시험 통과.
Linux kernel/full-tree 및 최종2,145파일 hash 검증 성공.
r29와 비교해 lib/libid6native.so만 변경됨. 새 요약의 실기 export는 확인 필요.
개인정보/원문 장치 로그/VM암호는 배포하지 않는다. 자동 flash 없음.

다른 PC: codex/id6-r30-release-20261009 또는 id6-v5-r30.
docs/HANDOFF.md → docs/id6-r30-can-response-and-summary.md에서 재개.
