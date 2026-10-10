# ID6 v5 r33 — 한 세션 종합 진단 후보

GPS뿐 아니라 차량 수신 필드, CarPlay lifecycle/위치 callback, 기기 센서와 부하를 함께 수집한다.
**실제 좌표/방향 송신, CAN0%, 독립 조도 전환은 미해결이다.**
UI/차량 선택/화면끄기/밝기38..100 및 MCU/CAN 펌웨어는 r32 그대로다.
이미지 변경 파일은 lib/libid6native.so 하나다. 승인 우회나 강제 CAN 블록 송신 없음.

- 전체 앱 RX의 채널/type 빈도와 D0/8B/8D 필드 변화, monotonic 도착 간격 분석.
- 속도/RPM/외기온도/주야간 앱 경로의 관측 여부와 미식별 후보를 구분.
- 좌표/방위/타각/회전율/휠속도/기어/후진/조도/오일·냉각수온/공기압은 의미 확인 전까지 미식별.
- IIO 조도/자기장/회전율, thermal/power 시작·종료 snapshot. 노출 여부는 하드웨어 부재 판정이 아님.
- CPU/memory/input 목록/wireless 통계 및 loadavg 관찰. 모니터의 정보이며 아이폰 내부 온도·전력은 아님.
- 기존 CAN 파일검증/TX/WIRE/UART/응답분기/화면 계측과 CarPlay 위치 callback 계측 유지.

설정 진단 시작 → 정차20초 → CarPlay/내비 연결 → 정차 상태 라이트 OFF/ON/OFF와 조향 좌/중앙/우를 따로 조작 → 가능하면 평소 안전한 짧은 주행 → 정차/CarPlay 해제 → 판매자 CAN 업데이트1회 → 종료/USB 내보내기.
각 조작 순서와 대략적인 시점을 함께 보내면 필드 식별에 도움이 된다. 주행 중 화면 조작 금지.
상세 순서: docs/id6-r33-wide-diagnostics.md. 2580 입력 불필요.

600초 monotonic, RX/events 각4MiB, 위치 export64KiB, 신규 snapshot 각16KiB 제한.
UART/입력 이벤트 장치를 열지 않는다. 원시 로그는 개인정보가 있을 수 있어 공개 업로드 금지.
필드 변화는 신호 의미 확정이나 CarPlay 전송 성공을 의미하지 않는다.

IMG: UI-ID6-r33.img /20,402,748bytes /제한20,689,468bytes /여유286,720bytes.
SHA256:b73e0dceaa6b8ae0116104630f90c1a6bf3e3cfc52d8cb370e6a680d8e7533e5.
관련62시험+기존379시험, Ubuntu native/ARM, Linux readonly kernel/full-tree,
최종2145파일 SHA256 검증. 실기 r33 동작은 미검증이며 자동 설치하지 않았다.

다른 PC: codex/id6-r33-release-20261010 또는 id6-v5-r33 → docs/HANDOFF.md.
문제 시 r32로 복귀. 기존/실패 빌드와 개인 로그는 삭제하지 않았다.
