# r34 — CarPlay 센서 전달 가능성 및 경로 계획 진단

> 설치 중단: 2026-10-10 사용자가 업데이트 후 CarPlay 불가 보고.
> 식별 TLV hook의 fp 저장 누락/스택 4bytes 차이를 재현. r35는 오류를 고치고 확대 로그를 유지한다.
> 아래는 역사적 진단 설계이며 실제 연결 성공을 증명하지 않는다.

2026-10-10. 실제 센서 송신 완성본이 아니다. 지원하지 않는 센서를 광고하거나 값을 주입하지 않는다.
GPS뿐 아니라 차량속도/방위/자이로/가속도/타각의 입력 가능성과 광고→요청→콜백→생성→전송 경로를 분리한다.
모든 가능성을 한 번의 로그로 확정할 수 있다는 보장은 없으며, 미관측/미식별은 지원 불가와 다르다.

## 가능한 입력과 현재 근거

- Apple WWDC16: 차량 속도·GNSS는 iAP2 위치 입력이며 속도는 dead reckoning에 사용된다.
- 공개 CPC200-CCPA 역공학: location IDs1..7는 GNSS fix, GNSS speed/course, satellites,
  vehicle speed, gyro, accelerometer, heading에 대응. 다른 플랫폼 자료이며 우리 전송 ABI의 보증이 아니다.
- 우리 원본 libiap.so SHA256 6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541:
  원래 ARM parser0x140ec를 실제 실행하여 ID1..7 → mask1/2/4/8/16/32/64,
  rate_raw1/1/4/4/4/4/2를 확인. rate 단위는 확정하지 않는다.
- 기존 실기 mask7은 ID1/2/3 요청이며, 별도 speed ID4 등은 선택되지 않았다.
  이는 GNSS RMC 내 speed/course가 없다는 뜻도, 추가센서 지원 불가라는 뜻도 아니다.
- 타각 직접 전달 항목은 미확인. 조향각≠차량 방위≠자이로 회전율.
  타각을 사용할 경우 속도·전후진·조향비·축간거리·시간·보정/정확도·실측과 함께
  차량 dead-reckoning 추정기의 입력으로 검증해야 한다. 정차/출발 절대방위를 만들어 내지 않는다.
- RPM/오일·냉각수온/타이어압은 현재 위치 sentence7종에서 직접 입력으로 확인되지 않았다.
  별도 차량정보 프로토콜 가능성과 내비 위치보조는 구분한다.

출처:
https://developer.apple.com/videos/play/wwdc2016/722/
https://developer.apple.com/videos/play/wwdc2017/717/
https://github.com/lvalen91/CPC200-CCPA_resources/blob/main/documentation/02_Protocol_Reference/usb_protocol.md
https://github.com/serein-morii/DiPlay-CN/blob/main/docs/BYD_NAVIGATION.md

## r34가 추가 관찰하는 것

기존 LCP1 record16bytes 형식 유지. 좌표/NMEA문장/인증/serial/기기이름/포인터를 저장하지 않는다.

| tag | 지점 | 저장 메타데이터 |
|---|---|---|
|7|0x140ec 요청 parser|항목ID, payload길이|
|8|0x10864 control builder|messageID, payload-builder 유무|
|9|0x109b0 transport callback 직전|messageID, 전송길이|
|10|0x109b4 callback 복귀|messageID, signed 반환값(성공 의미 미확정)|
|11|0x11644 identification handler|messageID, payload길이|
|12|0x6b48 SetHUIdentInfoData|입력길이, buffer유무|
|13|0x1043c TLV builder|parameterID, payload길이. 식별 builder caller 범위만|
|14|0x1097c transport callback 검사|messageID, callback유무|
|15|0x38dc raw API 진입|입력길이, buffer유무|
|16|0x10a70 raw transport 검사|입력길이, callback유무|
|17|0x10a90 raw transport 호출|전송길이|
|18|0x10a94 raw transport 복귀|입력길이, signed 반환값|

control builder 관찰은 ID0x1d00..0x1d05 및0xfffa..0xfffc만 제한.
tag13은 caller0x11c24..0x13de4와 parameterID≤34만 제한. **전체 광고 payload를 읽지 않으므로
센서 subtype별 광고 확인은 미완료**다. 이후 정적 RCP 데이터/식별 builder 구조와 교차 검증한다.
그 밖의 IPC/raw API가 위치를 전송하면 이 지점을 우회할 수 있다. 미기록≠전송없음.
libiap SendiAPRawDataToHS0x6b08→0x38dc→0x10a40는 별도 경로이며 r34에서 길이/호출 metadata만 계측한다.
raw payload를 읽지 않으므로 이 경로의 활동을 위치 전송으로 분류하지 않는다.
libcarplay SendiAPMessage0x88110→0x9fb5c는 context+0x328 및 내부 IPC를 사용한다.
일반 (id,payload,length) 함수로 간주해 호출할 근거가 없고 호출하지 않는다.

기존 위치계측1024records와 새route계측256records를 **별도 quota**로 유지.
전체최대20KiB/process/session; USBexport64KiB. 진단 gate/token/lock/errno/레지스터/flags 유지.
기존600초/RX-events4MiB/r33 센서 snapshot 제한도 유지. 버퍼 내용은 새 계측에서 읽지 않는다.
UI/차량선택/밝기38..100/화면끄기/MCU/CAN 진입 승인조건 변경 없음.

## 구현 결정 순서

1. 실제 링크의 광고 component/subtype, identification accepted/rejected, 폰 요청 ID를 대조.
2. 차량속도부터 실제 단위/분해능/신선도/전후진과 시간축을 검증.
3. 차량/외부 GNSS의 수신 존재·좌표·accuracy/fix/course를 확인. 수신 없음은 추측으로 채우지 않는다.
4. libiap 메시지 builder, raw API, middleware IPC 중 실제 사용하는 경로와 encoder ABI/수명 확인.
5. 소스 검증된 항목만 capability에 반영하고, 아이폰이 요청한 항목만 송신하도록 별도 후보 구현.
6. transport callback 실행/반환뿐 아니라 아이폰 수신 및 내비 활용을 확인.
7. 방위/gyro/accelerometer는 좌표축/장착 방향/바이어스/시간/정확도를 확인 후 순차 확대.
8. 같은 충전·연결·운행 조건으로 배터리/온도 비교. 외부 GNSS 전달은 아이폰 GNSS OFF 명령이 아니다.
   무선 CarPlay+무선 충전+내비+Spotify 부하도 남는다. r34로 배터리 개선을 입증하지 않는다.

## 실기 한 세션

USB준비 → **연결 전 설정 진단 시작** → 약20초 baseline → CarPlay 연결/내비 실행 →
정차 상태 조향 좌/중앙/우, 라이트OFF/ON/OFF를 따로 시행 → 평소 안전한 짧은 주행 →
정차 상태에서 내비 종료/CarPlay 해제 → 가능하면 재연결/내비 실행으로 재협상 관찰 →
정차 후 판매자 CAN 업데이트1회 → 종료/USB 내보내기.10분 이내, 주행 중 조작 금지.
각 행동의 대략적인 시점을 함께 보낸다. 연결 이후 진단을 시작하면 초기 광고가 안 찍힐 수 있다.
없는 항목을 찾으려 무리한 차량 조작/공회전 가속을 할 필요는 없다.
원문 로그는 ignored build/device-logs/에만 보관하고 업로드하지 않는다.

PC: tools.audit_carplay_routes / tools.analyze_id6_session ZIP.
route_plan은 항목별 requested/source/encoder/광고/폰활용 검증을 구분하고 다음 gate를 제시한다.
시험/빌드 수치와 IMG 해시는 releases/id6-v5-r34/verification.json 참조. 실기 r34 미확인.
