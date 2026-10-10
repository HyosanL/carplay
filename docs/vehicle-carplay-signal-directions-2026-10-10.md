# 차량·CarPlay 신호 방향과 즉시 조도 전환 조사

## 결론 / 구현 범위

현재 아이폰의 조도값을 CarPlay로 받아 모니터 밝기를 바꾸는 경로는 식별되지 않았다.
CarPlay가 양방향 통신이라는 사실은 모든 휴대폰 센서가 공개된다는 뜻이 아니다.
헤드유닛이 받는 미디어/화면/세션 정보와 차량 ECU에 쓰는 CAN 명령도 서로 다르다.
이번 수정은 원본 신호 변환 검증과 **호스트 전송 준비 계약**이다. 실제 앱에 송신기를
삽입하거나 MCU/CAN을 변경하지 않았고 새 IMG도 만들지 않았다. 기기 전송 완료가 아니다.

## 아이폰 → 헤드유닛 → 차량

- Apple의 [contentStyle](https://developer.apple.com/documentation/carplay/cpsessionconfiguration/contentstyle)은
  차량이 주변 밝기에 따라 선택해 내비 앱에 알려주는 값이다. 차량 → 아이폰 방향이며
  일반 UI의 light/dark 모드와도 별개다. 휴대폰 자체 조도 측정의 반환 경로로 쓰지 않는다.
- [SensorKit 조도 API](https://developer.apple.com/documentation/sensorkit/srsensor/ambientlightsensor)는 존재한다.
  하지만 [승인된 연구용 entitlement](https://developer.apple.com/documentation/sensorkit/configuring-your-project-for-sensor-reading)가
  필요하고 [새 데이터의 24시간 보류](https://developer.apple.com/documentation/sensorkit/srfetchrequest)가 있다.
  일반 앱/헤드유닛 수정만으로 즉시 조도 전환에 사용할 수 있는 API가 아니다.
  24시간 제약은 Apple 문서의 JSON primaryContentSections에서도 확인했다.
- [UIScreen.brightness](https://developer.apple.com/documentation/uikit/uiscreen/brightness)는
  0~1 화면 밝기 설정이다. lux가 아니며 수동 밝기 설정도 영향을 주므로 대체 조도센서가 아니다.
- 실내의 고정 위치 센서는 운전자 눈 주변 밝기를 반영할 가능성이 있다. 반면 휴대폰은
  충전 위치·가림·주머니 등으로 측정 조건이 바뀔 수 있다. 이는 배치에 관한 추론이고
  현재 아이폰 Air/실차 센서 측정으로 확인한 결과는 아니다.
- 별도 휴대폰 앱과 사용자 정의 통신 경로를 만들어도 센서 접근 제약은 그대로다.
  카메라 노출을 대용 측정에 쓰는 방식은 카메라 가림/발열/동작 조건 때문에 채택하지 않았다.
- 현재 앱에서 휴대폰 lux 수신 / 임의 차량 CAN 쓰기 API는 확인하지 못했다.
  이 결론은 확인한 경로에 한정되며 모든 비공개 CarPlay 프로토콜의 부재를 증명하지는 않는다.

## 현재 앱 입력 분류

원본 libzkgui SHA256: `cd39b071ee387b1e628d98058f8590048f67fb972cd47da7194da7046271084d`.
앱 RX는 CAN 칩/MCU를 거친 프레임이지 원시 차량 CAN 전체가 아니다.

| 신호 | 원본 경로 / r35 관측 | CarPlay 용도 / 조건 |
|---|---|---|
| 속도 | D0/43/55, 1byte → state+5ec; 575회 | 첫 전달 후보. mph 표시 분기 0.62137로 km/h 근거 있음. 실차 단위·보정, 기어/방향, 요청과 실제 전송 ABI 확인 필요 |
| RPM | D0/43/5c, BE16 → state+5f0; 925회 | 계기용. 좌표·yaw·heading으로 변환해 보내지 않음 |
| 외기온 | D0/43/71, (raw−128)*0.5°C → state+600; 4회 | 온도 표시. 조도나 위치 보조값 아님 |
| 주야간 | 8D/0 또는 1; 이번 세션은 1 두 회 | 기존 CarPlay night-mode 안내 입력. 지연된 전조등 신호를 대체하는 독립 조도가 아님 |
| safety3 | D0/43/70 → bool state+4a; 1회 | 원본 debug명까지 확인. lux 아님. 안전벨트 등 구체 의미는 아직 단정하지 않음 |
| 43/72 및 11/02 | 관측되지만 의미 미확정 | 연료/타각 등으로 추정 송신 금지 |
| 8C boolean | 원본 state+59, 수신 1회 | 후진 후보이지만 이 값만으로 기어/방향 확정하지 않음 |
| GPS·절대방위·타각·yaw·개별휠속도 | 검증된 공급원 미식별 | 없는 값을 RPM/속도 등으로 꾸며 보내지 않음 |

`tools.audit_vehicle_signal_routes`는 원본 ARM 코드를 실행해 속도/RPM/외기온 변환을 검증한다.
현재 night-mode API 호출은 `0x21a05c`, `0x22a8f4`, `0x22b0a0`이며 모두 state+45를 사용한다.
역사 문서의 다른 주소를 현재 OTA에 그대로 적용하지 않는다.
`light_data`/`light` 같은 심볼명만으로 연속 lux 입력이 있다는 증거로 삼지 않는다.

## 만들어 둔 전달 준비 경로

`mods/carplay_vehicle_route.py`:
검증된 channel5 프레임 → whitelist 변환 → 단일 최신 속도 샘플 → 연결/요청/단위/기어/
신선도/세션/encoder·WiFi transport 검증 → 내부 정규화 샘플.

- 체크섬 검증된 프레임만 호출자가 제공한다. raw UART 파서를 새로 대체하지 않는다.
- 세션 변경은 샘플/요청 초기화, 오래된 도착은 무시, 유효기간 2초.
- 속도는 explicit ID4 요청과 요청 의미 검증이 있어야 준비된다.
- r35에서 요청된 ID1/2/3만으로는 속도 송신 준비를 통과하지 못한다.
- 실제 encoder/transport가 없어 wire_payload=None, sent=False를 유지한다.
- RPM/온도/안전/미식별/제어 프레임을 위치 송신으로 자동 전달하지 않는다.

실제 적용의 남은 순서는 (1) 속도 단위/방향 공급원 확인, (2) 활성 무선 CarPlay의
위치 공급자 등록과 encoder/IPC ABI 검증, (3) 올바른 지원 광고 및 아이폰 요청,
(4) 실제 송수신과 아이폰 활용 확인이다. 공급자 NULL을 no-op으로 채우는 IMG는 만들지 않는다.
GNSS 공급원이 없으면 속도 보조만으로 아이폰 GPS를 대체할 수 없으며 배터리 절감도 보장 못 한다.

## 전조등 대신 쓸 파라미터 판단

현재 검증된 입력에 즉시 주변 밝기를 알려주는 더 적절한 파라미터는 없다.
외기온/RPM/속도/시간을 터널이나 그늘 조도로 간주하지 않는다.
실제 연속 lux 센서 또는 전조등 지연 전에 생성되는 밝기 판단 신호를 확보해야 한다.
확보되면 히스테리시스·유효기간·센서 이상 시 기존 입력 복귀를 검증한 후 적용한다.
지금은 근거 없는 임계값으로 기존 밝기 제어를 바꾸지 않았다.

## 시험

`py -3.12 -m pytest tests/test_carplay_vehicle_route.py tests/test_vehicle_signal_routes.py tests/test_carplay_location_provider.py tests/test_carplay_location_bridge.py -q`

51시험 통과. 호스트 계약/원본 ARM 변환 검증이지 기기 송신·아이폰 활용 검증이 아니다.
실기 자료: C56DE5A3 첨부 r35 ZIP. 원시 로그/위치/인증자료는 공개 업로드하지 않는다.
