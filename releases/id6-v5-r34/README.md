# ID6 v5 r34 — CarPlay 센서 경로 계획 진단 후보

> **설치하지 마세요.** 업데이트 후 CarPlay 불가 보고와 식별 함수 스택 재현 오류 발견.
> 개선 진단 후보: id6-v5-r35. 기존 IMG는 이력 보존용이며 수정/교체하지 않았습니다.

IMG: UI-ID6-r34.img /20,406,844bytes /제한20,689,468bytes /여유282,624bytes.
SHA256:1551c1bd92f5bf9ee3556f6cbdc4d1608b2e73ccf8f286e35ebdd21282896b22.
관련107시험+기존379시험, Ubuntu native/ARM, Linux readonly kernel/full-tree,
최종2145파일 SHA256 검증 통과. 빌드 검증은 실기 센서 전달 성공이 아니다.

실제 위치/속도/방위 송신 완성본이 아니다. CAN0%/독립 조도 전환도 미해결이다.
GPS·차량속도·gyro·accelerometer·heading의 지원 광고/요청/소스/encoder/transport/아이폰활용을 분리해 계획한다.
타각은 heading이나gyro로 바꿔 보내지 않는다. 직접 타각 sentence는 미확인이다.
UI/차량선택/밝기38..100/화면끄기/MCU/CAN 및 업데이트 승인 조건은 r33 그대로다.

- 식별 입력 길이와 식별 message/parameterID·길이. 전체 광고 subtype payload는 읽지 않는다.
- 요청 parser의 항목ID 및 기존 요청 mask/rate, 시작 callback 존재·호출·복귀.
- 식별/위치 control message builder와 transport callback 존재·호출·반환.
- 별도 raw API/transport 활동 길이·존재·반환. 이 활동을 위치 전달로 자동 분류하지 않는다.
- 호스트 분석기에 항목별 requested/미확인 조건과 다음 구현 gate를 정리하는 route_plan 포함.
- r33 차량RX/센서/부하 및 기존 CAN진단 유지. 새로운 센서값/지원광고를 주입하지 않는다.

설정에서 **CarPlay 연결 전에 진단 시작** → 정차20초 → CarPlay/내비 → 정차 조향/라이트를 각각 조작 → 안전한 짧은 주행 → 정차 후 해제/재연결·내비 → 판매자 CAN 업데이트1회 → 종료/USB내보내기.
10분 이내, 조작 시점을 함께 메모. 주행 중 화면 조작 금지. 2580 입력 불필요.
상세: docs/id6-r34-carplay-route-plan.md. ZIP은 공개 업로드하지 않는다.

기존 location1024와 새route256records/process/session 별도quota. 전체최대20KiB, USB64KiBcap.
600초/RX-events각4MiB/r33 bounded snapshots 유지. raw payload/좌표/인증을 새 계측에서 읽지 않는다.
지원 가능성과 실제 전송 성공은 다르며, 한 로그로 모든 미지의 경로를 확정할 수는 없다.
외부 GNSS 전달은 아이폰 GNSS를 끄는 명령이 아니다. 배터리·발열 개선도 미입증이다.

다른 PC: codex/id6-r34-release-20261010 / id6-v5-r34 → docs/HANDOFF.md.
tools.audit_carplay_routes, tools.analyze_id6_session ZIP. static-route-audit.json에 원본 ARM parser 감사 포함.
실기 r34 미검증. 자동 설치하지 않았다. 문제 시 기존 r33으로 복귀.
