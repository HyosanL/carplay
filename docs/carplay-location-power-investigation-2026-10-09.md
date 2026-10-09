# CarPlay 위치 입력 / 아이폰 발열 조사 — 2026-10-09

> **정정:** 아래 GPS START/STOP와 type0x14를 GNSS 요청이라고 해석한 부분은 폐기한다.
> 보관 MCU 실행 결과 type14는 AUX/비AUX 내비 안내음 제어였다.
> 문자열만으로 GPS 요청이라고 판단한 것은 오류였다.
> 최신 근거: carplay-can-followup-2026-10-09.md. 아래는 정정 전 조사 이력이다.

## 범위와 결론

사용 환경: iPhone Air, 무선 CarPlay + 무선 충전, 카카오내비 또는 티맵,
Spotify. 사용자 관찰은 발열/배터리 소모이며 원인별 온도/전력 측정은 없다.
이번 변경은 PC 분석기와 조사 문서뿐이다. 새 IMG나 GPS 전달 패치를 만들지 않았다.
UI, CAN 승인 절차, 화면 끄기, 기기 밝기 설정은 변경하지 않았다.

Apple CarPlay 규격은 차량 GNSS 위치와 속도를 아이폰에 제공하는 경로를 지원한다.
위치 추적/보간 정확도에는 도움이 되지만 내비 계산과 CarPlay 화면 생성은 아이폰이 한다.
차량 GPS 제공만으로 폰 GNSS를 끄거나 발열/전력 감소를 보장할 수 없다.
순정 NBT에 GPS가 있다는 사실도 이 애프터마켓 앱에 좌표가 들어온다는 증거는 아니다.
조향각은 절대 방위나 yaw rate와 다르며 단독으로 위치를 만들 수 없다.
확인되지 않은 좌표, 조향각 또는 RPM을 위치/조도로 변환해 보내지 않는다.

## 로컬 최신 OTA 정적 조사

기준: build/base_ota/lib/libzkgui.so (OTA20260910); 주소는 ARM 가상주소.

- 0x285df0 callback: event9/10, r1==3 경로에 GPS START/STOP 로그가 있다.
- GPS 시작 경로0x285e90은 state+0x4d를 검사하며, 조건 만족 시
  0x285eb0에서 sendProtocolTo(channel5,type0x14,1byte payload01)를 호출한다.
- 종료 경로0x285e44는 같은 type0x14에 payload00을 전달한다.
  요청 의미는 문자열/코드에 의해 확인되지만 상대 MCU 처리와 실제 GNSS 수신은 미확인.
- libiap.so에는 _payloadMsgStartLocationInfo 문자열이 있다. 이것만으로 전송 성공이 아니다.
- libcarplay.so는 SendiAPMessage, ChangeResourceMode, TakeScreen/UntakeScreen,
  BorrowScreen/UnborrowScreen 등을 export한다. API signature/호출 계약은 미확인이다.
- GUI의 lylinkapi_cmd PLT는0xdd5d8. 정적 직접 BL 호출은0x217d60 timer에서
  r0=1로 호출한다. 이 경로를 GPS 전송 API라고 판단할 근거는 없다.
- CarLife/Android Auto/Huawei HiCar의 GPS 문자열과 protobuf는 CarPlay 근거로 쓰지 않는다.
- D0 43/55는 속도 상태+0x5ec, D0 43/5c는 RPM 상태+0x5f0에 저장된다.
  이 상태가 CarPlay 위치 메시지에 연결되는 경로는 확인하지 못했다.
- 조향각 전달 경로, GPS fix/좌표 메시지 포맷, 낮은 FPS 설정, HEVC 지원을 확인하지 못했다.
  'fps' 문자열만으로 영상 제한 옵션을 만들지 않는다.

## 최신 실기 로그의 한계

로컬 ignored build/device-logs/native-r29-20261009/ID6-DIAG-NATIVE.
약42초/693events, channel5 RX109valid frames, dropped/truncated0.
GPS START/STOP 마커는 없다. CarPlay 접속/내비 실행 재현 캡처였다고 확인되지 않아
GPS 부재나 전달 실패를 뜻하지 않는다. APP 로그가 vendor library 전체를 포괄하지도 않는다.
PC 분석기에 요청 마커 횟수와 전달 미검증 상태를 별도로 추가했다.
이 요약에는 좌표/기기 식별 문자열을 포함하지 않지만 기존 전체 보고서/원본은 여전히 비공개다.

CAN: UART 최종9byte AA55 0005 4C 10 04 00 9B 두 회 성공.
DE00/00 일곱 회, DE10/04 시작승인 없음. 승인 상태 분기에도 도달하지 못했다.
파일 검사 통과 후 MCU/CAN 시작 handshake 구간에서 멈춘다는 증거이며,
현재 CAN firmware 버전 검사 거부로 볼 수 없다. 강제 데이터 전송/MCU 교체는 하지 않는다.
8D0/1에 SDK100/38이 대응한다. 실제 조도 즉시 전환은 아직 미해결이다.

## 다음 실기 확인: 주행 중 조작하지 않기

추가 사용자 증상: 출발 시 내비 방향 오판. GNSS 이동 방향(course)과 차체 절대 방위
(heading)는 다르다. 단일 일반 GNSS의 이동 방향은 정차 시 차체 방위를 보장하지 않는다.
조향각은 바퀴 방향, yaw rate는 회전 속도이며 둘 다 단독으로 초기 절대 방위를 주지 않는다.
차량 heading/자력계/보정된 dead-reckoning 출력과 정확도/유효성/시각/전후진 상태가
앱에 들어오는지, vendor iAP2 위치 입력이 이를 지원하는지 별도로 확인해야 한다.
마지막 이동 방향을 정차/후진/재부팅 후에도 유효 heading처럼 강제하면 오히려 오판할 수 있다.
아이폰 위치를 차량 전방 기준으로 가정하거나 조향각을 heading으로 전송하지 않는다.
재현 캡처는 정차 후 접속 → 잠시 정차 → 안전한 직진 출발 → 정차/종료로 수행하며,
주행 중 기기 조작은 하지 않는다. 이 경우 지리 위치가 포함될 수 있어 원본은 비공개로 유지한다.

1. 정차 상태에서 설정의 진단 시작 → 무선 CarPlay 접속 → 내비 실행 →
   앱 홈으로 돌아오기 → CarPlay 복귀 → 진단 종료/USB 내보내기.
   연결 전부터 캡처해야 GPS 시작 요청을 놓치지 않는다. 한 회600초 이하.
   이 캡처로도 좌표 전달까지 입증하지 못하면 vendor GPS/리소스 callback 수동 계측을
   signature와 ARM 호출 보존 검사 후 설계한다. 위치 원문은 로컬만 보관한다.
2. 같은 경로/내비/음악/화면 및 비슷한 기온에서 각각15~20분 비교:
   A 무선 CarPlay+무선 충전, B 무선 CarPlay+충전 없음,
   C 기기가 지원한다면 유선 CarPlay+무선 충전 없음.
   시작/종료 배터리%, 충전 중단/온도 경고, 끊김을 기록한다.
   충전 중 배터리%는 실제 소비전력 측정이 아니다. 폰을 충분히 식힌 후 비교한다.
   직사광선/밀폐 수납을 피한다. 온도 경고가 나면 테스트를 중단하고 식힌다.
3. 앱 홈/화면 끄기 중 CarPlay 영상 소유권 반환 여부 조사.
   검정 overlay만으로 폰의 영상 인코딩이 멈추지는 않는다.
   Apple은 native UI 표시 시 CarPlay 영상 stream 중단과 오디오 유지 모델을 설명한다.
   실제 해당 vendor wrapper의 복귀/터치/오디오 계약 검증 전 임의 호출하지 않는다.
4. 순정 차량 GPS 좌표/속도 수신이 확인되면 정확한 iAP2 location feed 구현을 검토한다.
   스티어링 타각은 실제 센서 경로/단위/보정과 지원 메시지가 확보될 때만 별도로 검토한다.
5. CAN 다음 단계는 MCU0_00_94의 중계/부트로더 호환성 및 전용 진입 절차 확인이다.
   라벨 확인이 불가능하므로 판매자에게 앱 요청/응답과 CAN 파일 헤더만 전달할 수 있다.
   현재 MCU와 보관된2024 MCU를 같다고 가정하거나 구형 MCU를 flash하지 않는다.

## 공식 출처

- https://developer.apple.com/videos/play/wwdc2016/722/ — 센서/iAP2, 속도/GNSS, 영상 소유권.
- https://developer.apple.com/videos/play/wwdc2023/10150/ — 5GHz/HEVC 등 차량 시스템 최적화.
- https://support.apple.com/en-us/118431 — 무선 충전/내비/일사로 인한 온도 상승과 보호 동작.
- https://developer.apple.com/documentation/corelocation/getting-heading-and-course-information — heading과course의 구분.

기기 GNSS 전달, 열 개선, CAN 업데이트/조도 문제 해결은 모두 아직 실기 미검증이다.
