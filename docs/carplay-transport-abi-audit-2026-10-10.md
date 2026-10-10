# CarPlay 속도 전달 경로 심화 — 원본 ARM 실행 검증

## 이번 진전과 범위

원본 메시지 생성/전송 ABI와 lylinkapp 전송 delegate를 실행 시험으로 확인했다.
현재는 **호스트 분석/시험 변경**이다. 실제 기기의 활성 무선 transport 등록, 위치 문장 의미,
producer 수명/동시성은 미확인이라 송신 기능을 기기에 설치하거나 새 IMG를 만들지 않았다.
기기 전송 성공·아이폰 활용·배터리 절감으로 보고하지 않는다.

## 메시지 생성 / raw API

`tools.audit_iap_control_sender`는 원본 libiap SHA
`6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541`를 고정한다.

- `0x10864`: context, message ID, payload builder, builder userdata, stack flag.
- context+24hex → buffer 구조: +4 length / +8 capacity / +12 data pointer.
- 원본 TLV builder `0x1043c`: big-endian TLV 전체 길이(4byte header 포함), ID, payload.
- 원본 control header: `40 40`, BE16 전체 길이, BE16 message ID.
- context+48hex 전송 callback: buffer, length, context+20hex byte, context+0 userdata, stack flag.
- 원본 코드를 실행해 opaque fixture와 messageID FFFB의 헤더/인수/반환을 검증했다.
  FFFB 헤더 시험은 **유효한 GPS/차량속도 payload를 만들었다는 뜻이 아니다**.
- `SendiAPRawDataToHS`는 handle[0]의 parent+144hex gate를 확인하고 parent+104hex sender로
  그대로 bytes를 넘긴다. control header를 추가하거나 location sentence를 만들지 않는다.
- 음수 callback 반환과 null callback / raw gate OFF 및 원본 스택 복귀를 검증했다.
- r35 계측 OFF 상태의 전체 control sender 실행 결과가 원본과 동일함도 확인했다.

## lylinkapp 객체와 delegate

원본 app SHA `e4387a068fb138d05d150ae893db044797b9fe7a6e0b58db014dcddce5d6e95f`.
CreateiAP2 호출:22ba4/265e4/2689c/26a24. Start:22bfc/26950, Destroy:24ee4/26218.

app config+118hex에 등록되는 callback `0x25d48`은 전역 state pointer0x462d4를 통해
state+13chex의 동적 callback으로 tail branch한다. callback 등록은26940,
시작26950, 해제경로26a3c의 callback zero 저장까지 추적했다.
기기에서 이 경로가 **현재 활성 무선 세션**인지 아직 확인하지 못했다.

원본 delegate 실행은 buffer/length/r2와 stack flag를 유지하지만 **r3은 callback 주소로
덮어쓴다**. downstream ABI에 userdata가 보존된다고 가정하면 안 된다.
미등록 시0으로 돌아오며 전송하지 않는다. 따라서 반환0만으로 성공을 판정할 수 없다.

## 이름이 비슷한 함수의 함정

libcarplay SHA `df09c9150d14ed85e1207b71fbaa5a65dd5805e5a8823f88e143d61711ec87fd`.
공개 `SendiAPMessage`0x88110 →9fb5c는 CarPlay object+328hex queue에
고정 callback8afdc/CarPlay object userdata를 넣는다.
원본 실행에서 r1/r2 buffer·length를 바꿔도 queue 인수가 동일함을 재현했다.
이 경로를 임의 센서 buffer 송신 API로 쓰지 않는다. 다른 비공개 경로의 부재를 증명하지는 않는다.

## 식별 메시지 해석 정정

r35 식별 metadata의 parameter24는 원본 함수명
`_addMsgParamWiFiWirelessCarPlay`(함수11f74, ID24 설정11fdc)에서 생성된다.
**위치 기능 광고의 증거가 아니다.** Wi-Fi component가 광고된 사실도 현재 활성 세션이
Wi-Fi라는 증거는 아니다. 기존 기록도 광고 성공을 미확인으로 취급했으므로 송신 gate는 유지한다.

## 다음 실제 적용 gate

1. 실제 세션의 transport 종류/등록 callback/수명 식별. pointer나 인증bytes는 로그로 빼지 않는다.
2. 독립 속도 요청ID4의 실제 의미와 지원 광고 검증. 현재 로그의 요청은1/2/3이다.
3. 속도 단위 실차 보정, 기어/전후진 공급원 확인. RPM/온도/unknown을 대체 입력으로 쓰지 않는다.
4. 해당 요청에 맞는 속도 문장 encoding과 동시성-safe sender 구현.
5. 로컬 실행 회귀시험 및 Linux IMG 검증 후 실기 수신/아이폰 활용 확인.

사용자가 현재 해야 할 추가 설치는 없다. r35 설치본 유지. CAN0%와 독립 조도 전환은 미해결.

## 재현

`py -3.12 -m tools.audit_iap_control_sender`

`py -3.12 -m tools.audit_iap_session_delegate`

`py -3.12 -m pytest tests/test_iap_session_delegate.py tests/test_iap_control_sender.py tests/test_carplay_vehicle_route.py tests/test_carplay_route_trace.py tests/test_carplay_location_provider.py tests/test_vehicle_signal_routes.py -q`

112시험 통과. mock transport만 사용하며 실제 UART/socket/아이폰 I/O 없음.
