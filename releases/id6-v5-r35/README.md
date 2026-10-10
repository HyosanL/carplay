# ID6 v5 r35 — CarPlay 연결 오류 수정 + 확대 진단

IMG: UI-ID6-r35.img /20,406,844bytes /제한20,689,468bytes /여유282,624bytes.
SHA256: d00dd1c8867cd07992657d90b093e4ba11d191e78e447462df546e0a6ac8da7c.
관련120시험+기존379시험, Ubuntu native/ARM, Linux readonly kernel/full-tree,
최종2145파일 SHA256 검증. 빌드 검증은 실제 연결 성공이 아닙니다.

r33 단순 복구판이 아닙니다. r34의 식별 함수에서 fp(r11) 저장 누락으로 스택이
4bytes 달라지는 오류를 고쳤으며, CarPlay 송신 기능 준비에 필요한 확대 로그를 유지했습니다.
원본 식별 함수 전체 실행/복귀, 스택 인수, 생성 bytes, callback 인수 및 레지스터 비교 포함.
실제 iPhone 연결 복구는 아직 실기 확인이 필요합니다. r34는 설치하지 마세요.

- 식별 message/parameterID·길이, 센서별 요청ID와 mask/rate.
- 위치 callback 존재·호출·복귀, control 생성 및 transport 존재·호출·반환.
- 별도 raw API/transport 활동. raw 활동을 위치 전달로 자동 판정하지 않음.
- 기존 CAN 업데이트 요청/WIRE/UART/RX/승인·거부 및 차량 RX·부하 진단 유지.
- UI/차량 선택/밝기/화면 끄기 유지. MCU/CAN 펌웨어와 승인 조건 변경 없음.
- 실제 센서값 송신, CAN0% 해결, 독립 조도 전환, iPhone GNSS OFF/배터리 감소는 미완료.

설치 후 우선 CarPlay 연결을 확인하세요. 성공하면 정차 상태에서 CarPlay 해제 →
설정의 진단 시작 → CarPlay/내비 연결 → 정차20초/안전한 짧은 주행 → 정차 후 재연결 →
가능하면 CAN 업데이트 시도1회 → 진단 종료/USB 내보내기. 10분 이내, 주행 중 조작 금지.
2580 입력 불필요. ZIP은 개인 자료이므로 공개 업로드하지 마세요.
로그의 콜백 반환은 iPhone 수신/활용 증거가 아닙니다.

location1024 + route256 records/process/session 별도 quota, 총20KiB.
진단600초/RX-events 각각4MiB/기존USB 제한 유지. 좌표/인증bytes 새 수집·주입 없음.

다른 PC: codex/id6-r35-release-20261010 → docs/HANDOFF.md,
docs/id6-r35-carplay-recovery.md, releases/id6-v5-r35/verification.json.
release의 verified-tree ZIP과 manifest는 소스/전체 파일 검증용입니다. 설치 대상은 IMG입니다.
자동 플래시하지 않았습니다. 이전 복구 시안/실패한 작업 폴더는 배포하지 않았습니다.
