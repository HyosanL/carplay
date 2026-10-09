# ID6 v5 r32 — CarPlay 위치 송신 준비/콜백 계측 후보

**차량 GPS/방향 송신 기능 완성본이 아니다. CAN0% 및 조도 즉시 전환도 미해결이다.**
기존 ID6 UI/차량 선택/화면끄기/밝기38..100을 유지한다. MCU/CAN 파일 변경 없음.

- iAP2 위치 요청의 콜백 존재·호출 경로·호출 후 복귀를 추가 기록한다.
- device-name/TTY-driver 목록을 읽기 전용으로 수집한다. UART 장치를 열지 않는다.
- 호스트 위치 송신 준비 코드 포함: 소스·정확도·신선도·연결/요청·어댑터 검증 실패 시 차단.
  이 호스트 코드는 기기 transport에 연결되지 않았고 실제 좌표를 보내지 않는다.
- PC ZIP 요약기는 CAN 시작wire와 대응 UART write, 승인/거절/무응답을 구별한다.
  내부 MCU↔CAN 선로는 앱에서 관찰할 수 없다. 승인 우회/강제 블록 전송 없음.

정차 상태에서 설정 진단 시작 → CarPlay 연결 → 내비 실행 → 진단 종료/USB 내보내기.
CAN 업데이트는 별도 진단 세션에서 판매자 원본으로1회. 주행 중 조작 금지.
ID6-DIAG-NATIVE ZIP을 보내면 된다.2580 입력 필요 없음.
기존 APP/raw logs에는 개인정보가 있을 수 있으므로 공개 업로드 금지.
600초(monotonic),RX/events 각4MiB,위치metadata1024records/process/session,export64KiB 유지.

IMG: UI-ID6-r32.img /20,402,748bytes /제한20,689,468bytes /여유286,720bytes.
SHA256:8557de4e1994fb3027538bd1819f54b5f0062136a52765a99d6150221a02cb7c.
Ubuntu native harness/ARM compile,기존379시험+별도55시험,Linux readonly mount/full-tree,
최종2145파일 SHA256 검증 통과. 실기 r32 계측/CarPlay 안정성은 미확인.
문제 시 기존 r31 복귀. 기기에 자동 설치하지 않았다.

다른PC:codex/id6-r32-release-20261009 또는id6-v5-r32.
docs/HANDOFF.md → docs/id6-r32-location-preparation.md.
