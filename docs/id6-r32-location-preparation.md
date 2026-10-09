# r32 — CarPlay 위치 송신 준비 및 앱 범위 CAN 조사

2026-10-09. 위치/방향 송신, 발열 개선, CAN 업데이트 0%, 조도 전환은 아직 해결되지 않았다.

## 실제 증거와 필요한 것

최근 사용자 ZIP: iAP2 location message 0xFFFA 및 시작 분기(mask7/rate raw4) 확인.
이는 아이폰의 요청 경로 확인이며 콜백 존재/실행/위치 송신 성공 증거는 아니다.
rate4의 단위 및 mask의 문장 이름은 아직 검증하지 않았다.

| 항목 | 현 상태 | 송신 전 필요한 확인 |
|---|---|---|
| CarPlay 위치 요청 | 실제 도달 확인 | 연결 종료/요청 종료 수명 관리 |
| 차량 위치 | 앱에서 유효 좌표 미확인 | 실제 GNSS 소스, 유효 fix, 정확도, 갱신 시각 |
| 차량 속도 | 기존 수신 경로 및 주행 변화 확인 | 송신 API의 단위/형식 및 위치와의 시간 동기 |
| 차량 절대 방향 | 미확인 | 북쪽 기준 방향과 정확도, 정차 시 유효 여부 |
| 조향각 | 절대 방향이 아니며 CarPlay 송신 미확인 | 지원 필드/좌표계/단위 검증, 방위로 대체 금지 |
| 위치 송신 API | 아직 ABI/인코딩 미확인 | 실제 송신 함수, iAP2 payload 형식, 세션 객체 소유권 |
| 아이폰 수신/활용 | 미확인 | 실제 수신 및 위치 소스 확인, 정차/주행 검증 |

Apple 공개자료는 차량 위치/속도 센서 정보의 CarPlay 사용을 설명한다.
따라서 프로토콜 차원의 가능성은 있으나 이 제품의 구현 완료를 뜻하지 않는다.
- https://developer.apple.com/videos/play/wwdc2016/722/
- https://developer.apple.com/videos/play/wwdc2017/717/
- https://developer.apple.com/documentation/corelocation/cllocationsourceinformation/isproducedbyaccessory

libcarplay.so의 export SendiAPMessage=0x88110은 내부0x9fb5c로 분기한다.
이 경로만으로 GPS payload 송신 ABI를 확정할 수 없으며 호출하지 않는다.
libiap.so 공개 export에서 위치 전용 sender를 확인하지 못했다. 이것만으로 내부 송신 불가능이라고 단정하지 않는다.

## 준비한 소스와 기기 후보

- `mods/carplay_location_bridge.py`: **호스트 측** 데이터 검증/송신 어댑터 준비 계약.
  앱/기기 실행에 연결되지 않았고 실제 iAP2 packet을 생성/송신하지 않는다.
  실제 GNSS 소스 및 어댑터 검증, 연결/요청 상태, monotonic 신선도, 좌표 범위/정확도 검사.
  누락된 방향 생성/조향각→방위 변환/아이폰 좌표 재전송 없음. 검증 실패 시 데이터 반환 안 함.
  `ready_for_verified_adapter`는 송신 성공이 아닌 사전 조건 만족이다. `sent=False` 유지.
- libiap의 선택적 `callback_trace=True` 확장: 0x14080 콜백 존재 여부, 0x14088
  non-null 호출 경로, 0x14098 호출 후 복귀를 메타데이터만 기록한다.
  실제 콜백 함수 주소/좌표/원문/인증 데이터는 기록하지 않는다.
  기존 r31 `apply()` 기본 결과를 유지하며 r32 helper capability에서만 확장을 선택한다.
- native export에 `location-source-inventory.txt`, `tty-drivers.txt` 추가.
  /dev의 tty/gps/gnss 이름 최대64개/4KiB 및 /proc/tty/drivers 최대8KiB.
  UART 장치를 열거나 baudrate를 바꾸지 않는다. 목록/실패는 GNSS 존재/부재 확정 증거가 아니다.
- UI/차량 선택/화면끄기/밝기 범위 및 MCU/CAN 파일은 변경하지 않는다.

현재는 위치 송신 준비/추가 계측 후보이지 차량 GPS 제공 기능이 완성된 펌웨어가 아니다.
다음 로그에서 콜백 null인지 먼저 구별하고, non-null이면 등록자와 데이터 producer/consumer를 추적한다.
기기에 실제 GNSS 소스가 없고 MCU가 좌표를 전달하지 않으면 앱만으로 좌표를 만들 수 없다.

## CAN 추가 진행

최근 ZIP에서 정확한 시작wire AA5500054C1004009B 두 회, UART9/9 두 회,
정상 RX408프레임, 시작 승인/거절0회. 파일 payload78496 및 checksum 정상.
last_start_status=0은 초기값이며 승인 아니다. raw CAN/MCU↔CAN 내부선로는 앱에 보이지 않는다.

`tools/analyze_id6_session.py`는 ZIP에서 알려진 파일만 메모리로 읽고 APP 원문/좌표 없이 요약한다.
각 멤버5MiB 제한, 중복 이름 거부, archive path 추출 안 함.
CAN WIRE 뒤의 감사된 UART enabled-check→write completion만 연결해 길이/결과를 확인한다.
다른 송신/APP event를 가로질러 잘못 묶지 않으며, epoch jump를 세션 길이로 계산하지 않는다.
시작 승인/거절/무응답을 구별하지만, MCU 중계 실패와 부트로더 실패를 단정하지 않는다.

앱에서는 새 승인 패킷을 만들거나 없는 승인 대신 블록을 보내지 않는다.
이미 전송된 명령 반복 횟수 증가, 내부 CAN UART 패킷을 앱 UART에 직접 쓰기,
보드/날짜 변조, MCU downgrade/flash 및 임의 reset은 근거/복구 수단이 없어 진행하지 않는다.

보관 MCU/CAN에서 확인된 경로는 현재 기기와 동일하다는 사용자의 가정을 조사 기준으로
유지하되, 설치된 MCU0_00_94의 일치가 검증된 것은 아니다. 현재 MCU 또는 CAN bootloader
자료를 확보하면 앱에서 안 보이는 경로를 추가 분석할 수 있다.

## 실기 확인

정차 상태에서 설정 진단 시작 → 무선 CarPlay 연결 → 내비 실행 → 진단 종료/USB 내보내기.
CAN 업데이트는 별도 세션에서 판매자 원본으로 한 번만 시험한다. 주행 중 조작 금지.
원시 ZIP은 로컬 ignored build/device-logs/에서만 보관하고 GH 업로드하지 않는다.

검증: 관련 ARM/콜백 전체 분기/송신 준비/CAN/요약 회귀55개 통과.
Ubuntu native harness와 ARM helper compilation 통과. IMG 검증 결과는 빌드 manifest가 기준이며,
소스 시험 또는 Linux 패키징 성공을 실기 위치 송신/업데이트 성공으로 간주하지 않는다.
