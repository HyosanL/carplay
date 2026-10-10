# ID6 v5 r36 — CarPlay 세션 경로 진단 후보

IMG: UI-ID6-r36.img /20,406,844bytes /제한20,689,468bytes /여유282,624bytes.
SHA256: 0c9132dae6b462e0ce0cab0ce89dcfec554846b61cb93834424641a48d9483c7.
기존120+새 관련70+빌드379시험, Ubuntu native/ARM, Linux readonly/full-tree,
최종2145파일 hash 검증 통과. 실기 CarPlay 연결/송신 성공은 아직 미검증입니다.

실제 속도/GPS 송신 기능은 아직 활성화하지 않은 진단판입니다.
r35의 CarPlay 스택 수정과 기존 UI/차량선택/화면끄기/밝기/CAN 진단을 유지합니다.
MCU/CAN firmware, 업데이트 승인 조건, 센서 기능 광고는 변경하지 않았습니다.

추가 수집: iAP 객체 생성 설정 / 시작·해제, location 요청 parent의 세션byte와
transport callback 유무, 식별·location control 전송의 세션byte.
이 값만으로 무선 세션/아이폰 활용을 자동 판정하지 않습니다.
주소/포인터·좌표·인증bytes·차량 신호를 새로 저장하거나 주입하지 않습니다.

기존 location1024+route256에 session128 별도 quota, process/capture 기준 최대22KiB.
진단은 기존600초 제한. RX/events 각각4MiB 및 기존 USB 보존 제한 유지.
최종 크기·SHA256·Linux 검증 결과는 verification.json과 IMG.sha256을 확인하세요.

## 실기 수집 순서

1. 정차 후 CarPlay 연결 해제.
2. 설정에서 진단 시작(2580 입력 불필요).
3. CarPlay 연결, 티맵/카카오내비 실행, 약20초 정차.
4. 여건이 허락하면 안전한 짧은 주행. 주행 중 화면/진단 조작 금지.
5. 정차 후 CarPlay 해제 → 다시 연결, 내비 실행, 약20초 대기.
6. 진단 종료/USB 내보내기. ZIP을 채팅에 첨부하되 공개 GitHub에는 올리지 마세요.

목적은 요청이 어느 세션에서 발생하는지와 실제 transport callback 경로의 활성 여부 확인입니다.
CAN 업데이트0%, 독립 조도 전환, iPhone GPS 대체/배터리 개선은 미해결입니다.
기기에 자동 설치하지 않습니다. 검증된 설치 파일은 UI-ID6-r36.img 하나입니다.

다른 PC: codex/id6-r36-release-20261010 / docs/HANDOFF.md /
docs/id6-r36-session-diagnostics.md. verified-tree ZIP은 소스/검증용이며 설치용이 아닙니다.
