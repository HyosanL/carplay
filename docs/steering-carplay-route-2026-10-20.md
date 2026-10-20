# 조향각 CarPlay 송신 요청: 원본 경로 검증과 남은 조건

사용자는 조향각도 CarPlay로 보내도록 요청했다. **송신을 활성화한 상태가 아니다.**
앱 입력은 확인했지만, 현재 찾은 CarPlay 위치 입력에 핸들 각도를 그대로 넣는 항목은 없다.
이를 차량의 실제 회전율 또는 절대 방위로 바꿔서 보내려면 별도의 근거가 필요하다.
이번 작업은 오프라인 분류/원본 실행 검증이다. 기존 CarPlay 속도 runtime, native helper,
GUI 라이브러리, MCU/CAN, 릴리스 IMG에는 변경이 없다.

## 앱까지의 입력과 실제 용도

- 보관 CAN `0x0C4 / 0x302` → 상태 `+0x1e` → `0x080040e0` → `D0 / 11 / BE16`.
- pinned 원본 GUI SHA256 `cd39b071ee387b1e628d98058f8590048f67fb972cd47da7194da7046271084d`.
- GUI listener `0x166a20`에서 selector `0x11`을 비교하고 `0x166bec`으로 분기한다.
  `0x166bec..0x166c28`은 BE16을 읽어 **정수÷18의 그림 인덱스**로 바꾼다.
  `angle_image_num` 로그 후 두 갈래의 이미지 경로를 만들어 `setBackgroundPic`에 준다.
  이것은 후진 가이드라인 이미지 선택 용도이지 각도 단위의 검증이 아니다.
- 원본 실행 결과 `539→29`, `540→30`, `1079→59` 인덱스. raw540을 물리 직진0°로 선언하지 않는다.
- C4와302의 전처리도 다르다. C4는 부호 구간을 재배치한 뒤÷22와 상한1080 처리,
  302는0x4D00..0xB3FF로 제한→오프셋 제거→÷24→상한1080→1080에서 빼기.
  C4의 raw0은558, 302의 raw0x8000은536이 된다. 단순히 raw−540을 degree로 송신할 근거가 없다.
- 설치된 CAN의 실제 버스 ID·영점·좌우 부호·도수 대응은 실차 ground truth로 별도 확인해야 한다.

`mods/carplay_vehicle_route.classify_frame`은 정확한 채널5/D0/11/3byte만
`steering_word_uncalibrated`로 분류하도록 보완했다. 0/1080 및 범위 밖 값은 제외한다.
이 Python 분류기는 설치 runtime이 아니다. `VehicleSpeedRoute`는 이 값으로 속도 표본을 만들지 않는다.

## CarPlay 입력 형식의 추가 근거

원본 libiap SHA256 `6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541`의
`0x140ec` 요청 파서를 직접 실행했다. 1..7은 각각 mask1,2,4,8,16,32,64이며
0/8/9/255/65535는 상태 mask를 추가하지 않는다. 해당 parser에서 임의의 steering용 ID8을 만들지 않는다.
이는 이 parser의 범위이지 모든 CarPlay 버전에 전용 조향각이 절대 없다는 증명은 아니다.

이번에 [공개 보관 SDK의 StringUtils.h](https://github.com/cvetaevvitaliy/carplay/blob/76e97ff9a1070e8b509339e3e7deef9cc6b92bff/carplay/sdk/AccessorySDK/Support/StringUtils.h)와
[StringUtils.c의 실제 NMEA 파서](https://github.com/cvetaevvitaliy/carplay/blob/76e97ff9a1070e8b509339e3e7deef9cc6b92bff/carplay/sdk/AccessorySDK/Support/StringUtils.c)를 확인했다.
Git blob은 각각 `fd10b257999bd974f3cc2f88eb93a4bfa370995c`, `1779a44442d15496c420b26dafbd2520b591c927`이다.
현재 Apple 인증·최신 공식 규격 확보를 뜻하지 않는다. 외부 SDK 소스 전체를 우리 저장소로 복사하지 않았다.

- `PAGCD`는 기준 시각, 표본 수, 반복되는 상대시각/X/Y/Z 각속도이다. **축별 단위는 degree/second**.
- 핸들을 한 방향으로 고정해도 차체는 계속 회전할 수 있다. 따라서 핸들 각도의 시간 미분도 차체 yaw가 아니다.
- `GPHDT`는 절대 방위다. 핸들 각도를 그대로 넣거나 초기 차량 방위를 임의로0°로 두지 않는다.
- 측정하지 않은 X/Y 축을 실제 측정0인 것처럼 만들거나, 센서 모델이 없는 상황에서 자이로 지원을 광고하지 않는다.
- 기존 PASCD의 C는 좌우 바퀴 결합 센서, 그 다음0은 미끄러짐 검출 필드로 헤더에 정의돼 있었다.
  이전 조사 문서의 "C/0 의미 미확정"은 이 공개 코드 범위에서 보완된다. 기존 송신 동작은 바꾸지 않았다.

비교한 [LIVI 작성자의 telemetry 분류](https://github.com/f-io/LIVI/blob/3fb5210f71ebc4b15d9aed034df8f0c28eda4f54/native/livi-helperd/crates/livi-core-proto/src/telemetry.rs)도
steeringDeg를 자체 표시용으로 두고 CarPlay Classic/Ultra에 연결하지 않는다. 이것만으로 프로토콜 전체의 불가능을 확정하지는 않는다.
[Apple의 CarPlay 시스템 설명](https://developer.apple.com/videos/play/wwdc2016/722/)은 속도·GNSS 보조와 폰 센서 병용을 설명하며,
조향각을 직접 전송할 수 있다는 근거로 사용하지 않는다.

## 진행을 막는 조건

1. 설치 CAN의 정규화값을 실제 핸들 각도로 교정해야 한다. 직진/왼쪽/오른쪽의 알려진 각도와 로그를 대응시켜야 한다.
2. 직접 차량 yaw 측정값을 찾거나, 사용자가 승인한 실험적 차량 모델(휠베이스·조향비·옵션별 가변비·속도/기어·축 방향)을 교정해야 한다.
3. 그 뒤 실제 측정/모델의 신뢰도를 판단하고 gyro 지원 광고·동일 세션 요청5·원래 owner-loop·최신성/오류 차단을 연결해야 한다.
4. 최종적으로 폰 수신/내비 동작을 확인해야 한다. PC 인코딩·콜백 성공만으로 터널/출발 방향 개선을 선언하지 않는다.

**현재 미교정 word를 gyro나 heading으로 위장하는 변경은 하지 않았다.**
다음 단계의 선택은 직접 yaw 공급원 추가 조사 또는 속도+조향각 기반 회전율 추정 실험이다.
후자는 원시 조향각을 그대로 전송하는 것과 다른 동작이므로, 사용자에게 이 차이를 알리고 방향을 확인한다.

## 재현·검증

`python -m tools.audit_steering_carplay --output build/steering-carplay-audit-20261020/report.json`.
GPIO·UART·차량·폰 접근 없음. GUI logger만 stub하고 실제 정수 연산을 실행한다.
iAP parser는 원본 context 조회와 logger만 stub하며 실제 ID 분기를 실행한다.
보관 CAN 원본 연산을 기준식과 대조한다.

새50시험과 기존 속도 native/runtime·CAN·차량 분류 시험을 포함해 **456 passed, 0 skipped**.
속도 native/runtime 회귀에는 r37과 동일한 Ubuntu ARM `runtime.so`
SHA256 `93a48feaf853e3b67b78932208a60d60ab5077bc08b85c4313199165a408aa37`을 명시했다.
실기 송신/새 IMG 검증은 아니다. 새 IMG·릴리스·자동 flash 없음.
