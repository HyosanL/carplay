# CarPlay 실제 송신 코어 구현 — 2026-10-10

## 완료 / 미완료

계약만 반환하던 Python route와 별개로, ARM에서 실행되는 C 인코더·송신 코어를 구현했다.
실제 vendor 앱에 후킹하거나 아이폰으로 전송한 상태는 아니다. IMG는 만들지 않았다.
승인된 UI/설치 라이브러리/MCU/CAN은 그대로이며 새 진단판 배포도 하지 않았다.

- `mods/carplay_speed_sender.c`, `.h`: 요청 파싱, PASCD 인코딩, FFFB control/TLV,
  native transport 호출, 세션 세대·disconnect·STOP·재연결·최신성·전송 제한.
- vendor adapter도 구현: caller가 검증한 현재 handle과 exported `SendiAPRawDataToHS`를
  bind하면 전체 control packet을 원본3인수 API로 전달. unbind로 handle/function/request 제거.
  아직 app 후킹/owner loop에 설치되지 않았으며 포인터 탐색/강제 gate 해제는 하지 않는다.
- 최대16개/512bytes, sample 최대2초, 송신 시도 최대1회/초. 기어 변화 시 이전 batch 폐기.
- 세션 변경 시 이전 요청/표본/callback 제거. 오류 후 같은 batch 재송신 안 함.
- raw km/h → m/s는 정수3자리 반올림. 단위가 검증됐다는 주장은 아니다.
- 실제 활성 WiFi/단위/기어/wire-format/지원 광고의 명시적 확인 없이는 전송 차단.
- 호출은 해당 iAP 객체의 소유 이벤트 스레드에서 직렬화해야 한다. 별도 worker가
  임의 callback/context를 건드리는 설계는 금지한다. 아직 이 vendor 이벤트 루프 연결이 없다.
- callback은 stack packet을 즉시 소비/복사해야 한다. 실제 downstream의 보관/복사 수명 확인 필요.
- callback 비음수 반환은 송신 시도일 뿐, 아이폰 수신·내비 활용 증거가 아니다.
- 아직 별도 구조화 기기 송신 로그를 export에 연결하지 않았다. core 반환값은 adapter에서 기록해야 한다.

## 새 외부 근거 (공개 RE, Apple 공식 규격 아님)

DiPlay-CN commit `d56473f387372b3c5401fda649fa4113ed35be43`의
[VehicleSpeedNmea.kt](https://github.com/serein-morii/DiPlay-CN/blob/d56473f387372b3c5401fda649fa4113ed35be43/shared/src/main/java/com/shilapi/xcertplay/transport/VehicleSpeedNmea.kt),
[Iap2LocationClient.kt](https://github.com/serein-morii/DiPlay-CN/blob/d56473f387372b3c5401fda649fa4113ed35be43/shared/src/main/java/com/shilapi/xcertplay/transport/Iap2LocationClient.kt),
[Iap2IdentificationClient.kt](https://github.com/serein-morii/DiPlay-CN/blob/d56473f387372b3c5401fda649fa4113ed35be43/shared/src/main/java/com/shilapi/xcertplay/transport/Iap2IdentificationClient.kt),
Iap2Messages.kt / Iap2WireCodec.kt를 열어 직접 확인했다.

- FFFA selector4, Identification component22의 sub-ID20, FFFB parameter0 문자열.
- 문자열 NUL 종결; control/TLV 길이는 기존 원본 ARM 실행과 대조.
- PASCD는 monotonic 첫 표본 시각, 기어, offset/m/s 쌍. 상수 C/0의 의미는 공개 소스도 미확정.
- GPS 없는 속도-only도 후보 경로다. GPS/GGA 지원을 허위 광고하지 않는다.
- 짧은 Bluetooth bootstrap과 활성 WiFi tunnel의 광고/요청을 분리하는 구현이 존재한다.

새 코드는 해당 Kotlin 구현을 복사/이식하지 않고, 관측 wire format을 정수·고정버퍼 C로
별도 구현했다. 공개 구현만으로 우리 vendor 스택/아이폰의 호환성을 보증하지 않는다.
[실제 헤드유닛 로그](https://github.com/HaToan/carplay-wifi-extractor/blob/main/iap2.log)의
P 기어/2개 정지 표본 golden을 native/ARM 양쪽에서 정확히 재현했다.
개인정보가 포함된 외부 원시 로그를 저장소에 복사하지 않았다.

## 검증

`tools.build_carplay_speed_core`: 기존 Ubuntu SSH, 새 mktemp, gcc ASan/UBSan harness,
freestanding ARM .so 빌드, undefined/DT_NEEDED 없음 확인, ARM/original regression 실행.
비밀번호는 prompt/process env만; 공개 repo에 기록하지 않는다.

`tests/test_native_carplay_speed_sender.py`: 실제 ARM packet/sender 실행,
golden/NMEA checksum/기어/1~16표본/잘못된 요청/STOP/길이/오버플로/원본 SP 복귀,
생성 packet을 pinned 원본 `SendiAPRawDataToHS`에 넣어 mock callback에 그대로 도달 확인.
원본 raw gate/callback NULL 때 송신하지 않는 것도 검증.
`tests/carplay_speed_sender_harness.c`: 모든 proof 누락 차단, 오래된 세션,
기어 변경, 큐 제한, 최신성, 빈 batch, 재연결, 반환오류, rate limit, ASan/UBSan.

빌드별 SHA/시험 결과는 ignored `build/carplay-speed-core-*/verification.json`에 저장한다.
이 .so 단독은 설치/업데이트용이 아니다. Linux IMG 검증을 대체하지 않는다.

최종 코어 빌드 `build/carplay-speed-core-4c4696cf/libid6speed.so`:
SHA256 `f23709ba39c9e1d3030cc2c07cddf5100f7c450674481b72651ff519c0e750c0`.
Ubuntu ASan/UBSan harness 성공, freestanding ARM unresolved/NEEDED 없음,
코어/원본ABI/세션/CAN 관련96시험 통과. ARM에서 vendor adapter3인수 전달도 실행했다.
확장 회귀(기존 location/route/vehicle/CAN 버전 비교 포함)는247시험 통과.
시험 중 이미 실행한 함수를 뒤늦게 mock할 때 Unicorn TB cache가 이전 코드를 유지하는 문제를
발견해 해당 함수 cache를 무효화한 뒤 시험한다. 이는 기기 패치가 아니라 emulator fixture 수정이다.

## r36 필드 해석 정정

원본 CreateiAP2 `64b4/64c0`: config+40hex → object+e8hex.
config+110hex는 `6538/6544`에서 object+ac로 복사된다. 따라서 r36 tag19를
transport mode라고 부른 것은 잘못이며 PC 분석기를 `config_110_raw_bounded`로 정정했다.
tag21/22의 object+e8는 mode 원본 필드가 맞지만 enum/WiFi 의미는 미확정.
배포된 r36 IMG의 바이트/해시는 변경하지 않았다. tag19 하나로 WiFi를 판정하면 안 된다.

## CAN 추가 진행

보관 MCU type dispatch `08004eae`에서 type4C→payload10/04/00→USART3 queue50/01을
실행 검증했다. 이 구간에는 별도 vehicle mode 상태검사 없이 중계된다.
다른 type/대상은 중계되지 않는다. 전체 UART parser/실제 설치 MCU는 별개다.
앱 명령을 바꿔야 한다는 근거는 나오지 않았다. 부트로더는 application MCE에 없어
앱 로그만으로 내부 MCU→CAN 전달/부트로더 응답을 분리할 수 없다는 제한이 유지된다.

## 다음 실제 연결 작업

1. Vendor WiFi 원본 entry/owner loop의 객체 수명·enqueue buffer 복사를 추적.
2. 원본 IdentificationInformation/RCP passthrough에서 component22 속도-only 삽입 위치 확정.
   bootstrap에 넣지 않음. 실제 요청4가 없는 현재 mask7만으로 보내지 않음.
3. D0/43/55 물리단위, 실제 기어/전후진 입력을 확인. 미확인 gear로 D를 기본값으로 넣지 않음.
4. owner thread의 callback/start/stop/tick과 native core를 연결하고 bounded 결과로그 추가.
5. 연결 회귀·Linux IMG 전체 검증 뒤 한 번의 연결/재연결/주행 실기 시험으로 수신을 확인.

현재 실제 GPS/절대방위/타각/조도 공급원 미식별, iPhone GPS OFF/배터리 개선 보장 없음.
