# 터널 단서 재조사 / 차량 속도 브리지 — 2026-10-11

## GNSS 상태와 현재 단서

최신 r36 실차 ZIP(2A4564FB)의 location-source-inventory.txt에는 안내 문구만
있고 tty-drivers.txt에는 일반 UART ttyS0..5 드라이버 범위만 있다.
실제 연결 포트/장치/GNSS fix 상태를 증명하지 않는다. IIO/thermal 노출은 unavailable.
GNSS fix/lost, 위성 수, HDOP/정확도, 독립 lux, tunnel flag는 아직 식별되지 않았다.
누락된 inventory로 GNSS 하드웨어가 없다고 단정하지 않는다.

현재 확인된 신호:8D 주야간 이진값, D0/43/55 속도,43/5c RPM,43/71 외기온.
8D의0→1과 주행 중이라는 사실은 터널 후보의 간접 단서지만, 야간 도래/그늘/
수동 점등과 구분할 수 없다. 8D가 실제 전조등 물리 상태와 항상 같다는 것도
별도 확인해야 한다. 이 단계에서 속도/RPM/온도를 독립 조도처럼 사용하지 않는다.
GUI의 GPS START/STOP는 보관 MCU 실행에서 내비 AUX 오디오 명령으로 확인됐다.
CarPlay 연결 상태/위치정보 요청도 GNSS fix 상태가 아니다.

추가 정적 조사에서 libdmsdpdvgps.so의 GpsReceiveLocationData/DrivingData 등을 발견.
SHA256 07ca96df413fa82a71a8f6d56d5132ca163bf390423db4f5e0906b7ecba4f808.
이는 DMSDP 서비스 데이터 처리 코드다. 함수명만으로 실제 차량 GNSS 공급원이나
CarPlay 아이폰의 GPS 상태 수신 경로라고 간주하지 않는다. Thumb 정적 분석에서
외부 데이터 파싱/콜백 전달 분기가 보이지만 세션 연결·수신 데이터·센서 원천 미확인.

## 사용자가 제안한 터널 휴리스틱

실제 GNSS 수신 품질과 fix/lost를 확보하면 다음을 후보로 시험한다:

- 진입 직전 라이트 off → on 전환과 GNSS loss가 근접: 주간 터널 후보.
- 이전부터 라이트 on + GNSS loss: 야간 후보. 다만 이전 주간 터널의 지연 점등이면 예외.
- 주간 후보에서 GNSS가 안정적으로 복귀하면 밝게 복귀하고, 실제 off가 들어올
  때까지 이전 소등 지연 상태를 기억한다. 사용자가 관측한 최대 지연은300초.
- 300초 지연 중 연속 터널 재진입을 단순 야간으로 재분류하지 않는다.
- 야간 후보의 GPS 복귀는 주간 복귀 조건이 아니다.
- GNSS 오류/주차장/도심 차폐/수동 점등/센서 stale과 전원 재시작을 별도 처리.

300초가 지나면 무조건 밝게 하는 정책은 적용하지 않는다. 라이트+GNSS만으로
실제 주변 밝기를 확정할 수 없으므로 이 방식은 독립 lux의 대체가 아닌 보조 추정이다.
시간 임계값/복귀 히스테리시스는 실차 측정 전 확정하지 않는다. 현재 앱에 미설치.

## 속도 연결 코드

mods/carplay_speed_sender.c/.h에 id6_carplay_owner_vehicle 추가:
체크섬 검증 완료된 channel5/D0/4355의 정확히3byte payload만
owner-thread 속도 sender로 전달한다. 다른 프레임은 NOT_SPEED_FRAME으로 무시.
단위/세션/지원 광고/요청4/최신성 등 기존 검증은 유지한다.
실제 기어 검증이 사라지면 pending 속도도 삭제해 옛 D 상태로 송신하지 않는다.
thread/generation 불일치는 다른 세션의 상태를 변경하지 않고 거부.

native sanitizer harness 및 ARM 시험에서 프레임36km/h →10.000m/s →PASCD/FFFB
→모의 SendiAPMessage, 원본 app delegate/복사 queue 경계까지 확인한다.
이것은 실제 GUI→CarPlay 프로세스 간 전달 설치나 아이폰 수신 완료가 아니다.
GUI thread는 이 함수를 직접 호출하면 안 되고 검증된 owner-loop로 샘플을 넘겨야 한다.
PRND 공급원 미확인, 후진 UI false를D로 바꾸지 않는다. 실제 hook/IPC 미설치, 새 IMG 없음.
GNSS 없어도 속도 송신 코어는 동작 가능하지만 올바른 이동 상태와 폰 요청은 필요하다.
CAN0%/독립 조도 목표는 미해결.

검증:Ubuntu ASan/UBSan harness 통과, native/ARM 빌드138시험,
기존 차량/iAP/세션/CAN 확대262시험 통과. git diff --check 통과.
산출물 build/carplay-speed-core-633bd2df/libid6speed.so,
SHA256 497b5c0f03de0c1a56df5e70de48053c00fc283cc2bba16757795b4e9015eced.
설치용 IMG 또는 폰 수신 검증 자료가 아니다.
