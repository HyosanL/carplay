# r33 — 한 세션에서 가능한 항목을 함께 확인하는 진단

2026-10-10. 차량 위치/방향의 CarPlay 송신, CAN0%, 독립 조도 전환은 미해결이다.
GPS만 따로 시험하지 않고 기존 RX/TX/앱/화면/업데이트 계측에 넓은 읽기 전용 관찰을 추가한다.
앱 기능/UI/차량 선택/화면끄기/밝기38..100과 MCU/CAN firmware는 유지한다.

## 수집 범위와 한계

| 대상 | 수집/분석 | 아직 판정하지 못하는 것 |
|---|---|---|
| 차량 수신 | 기존 필터 앞 모든 RX, 채널/type별 빈도. D0 selector별 변화 바이트/횟수 | 앱으로 안 오는 원시 CAN |
| 속도/RPM/외기온도/주야간 | 알려진 앱 경로의 관측 여부 | 단위/실차 값/CarPlay 전송 성공 전체 |
| 타각/차체 회전/휠속도/기어/후진/온도/공기압/조도 | 미식별 필드도 함께 목록화하여 조작 순서와 대조 | 변화만으로 필드 의미를 확정하지 않음 |
| 수신 시간 | RX/TX/WIRE BEGIN에 monotonic ms 추가, 완료패킷 도착 간격 | 센서 자체 측정 시각, 0/없는 timestamp의 간격 |
| CarPlay | 연결/영상/foreground/background/disconnect 문구 횟수, r32 위치 콜백 존재/호출/복귀 | 아이폰 수신/사용, 인증 원문, 미지원 센서 송신 |
| 기기 센서 | IIO 조도/자기장/회전율 노출 속성 및 thermal/power_supply 시작·종료 snapshot | 노출이 안 된 하드웨어의 부재, 센서 보정/실차 의미 |
| 기기 부하/무선 | 약5 worker ticks 간격 loadavg와 wireless 통계, 종료 memory/cpu/input snapshot | 아이폰 내부 온도·전력, 발열 원인 확정 |
| CAN 업데이트 | 파일/체크섬/TX/WIRE/UART/응답 분기/상태/타이머/손실 요약 유지 | MCU↔CAN 내부선로 및 CAN bootloader의 실제 실행 |
| 화면 | 밝기 요청/SDK readback, blank/wake 유지 | 물리 휘도 및 실제 패널 상태 자동확정 |

## bounded 수집

600초 monotonic, RX/events 각4MiB, 현재/직전 세션만 유지.
위치metadata는 기존 process/session1024records 및 USB64KiB cap 유지.
센서 snapshot 각16KiB(시작·종료), sysfs root별 최대16entry, 고정 whitelist 속성만 읽는다.
새 input/memory/cpu/wireless 파일 각16KiB. 입력 이벤트 스트림/시리얼/GPS 장치를 열지 않는다.
`iio:deviceN` 이름을 허용하되 /, .., 제어문자 이름은 허용하지 않는다.
시작 snapshot 이후 주기 관찰을 지연시켜 초기 handshake burst와 수집 경합을 줄인다.
관찰기 자체 경합/4MiB 제한으로 누락될 수 있고 기존 dropped/truncated 카운터를 확인한다.
5ticks는 정확한5초 보증이 아니며 각 기록의 monotonic 값으로 실제 간격을 판정한다.
온도/전력 snapshot은 모니터 관련 값이고 아이폰 값으로 표시하지 않는다.

`tools.vehicle_signal_inventory`는 알려진 경로/미식별 후보를 분리한다.
unknown 원문 수치, VIN/MAC/기기명/APP 문자열은 요약에 출력하지 않는다.
필드당 count/변화 offset/횟수만 내고 units_and_vehicle_semantics_verified=False를 유지한다.
현재 parser는 기존 AA55 convention을 지원한다. unsupported/partial과 checksum 문제를 별도로 표시한다.
이 결과로 타각/좌표/온도를 자동 확정하거나 CarPlay에 주입하지 않는다.

## 한 번의 종합 수집 순서

10분 이내, USB 준비 후 **설정의 진단 시작 버튼**을 사용한다.2580 입력 불필요.

1. 정차 상태에서 시작. 약20초 그대로 유지하여 baseline 수집.
2. 무선 CarPlay 연결 → 내비 실행. 연결/내비 실행 시점을 메모.
3. 정차 상태에서 라이트 OFF/ON/OFF, 조향 좌/중앙/우 조작의 순서와 대략적인 시점을 메모.
   동시에 여러 조건을 바꾸지 않는다. 센서 가림/밝힘은 가능할 때 별도로 메모한다.
4. 속도 등 이동 시 변화는 평소 안전한 짧은 운행에서 관찰할 수 있다. 주행 중 화면 조작 금지.
   기어/후진 관찰은 안전한 주차 상황에서 가능할 때만, 무리한 조작/엔진 공회전 가속 불필요.
5. 정차 후 CarPlay 연결 해제 → 판매자 원본 CAN 업데이트1회 → 진단 종료/USB내보내기.
   정차·안전 상태 유지. 무한 재시도/승인 없는 전송 없음.
6. ID6-DIAG-NATIVE ZIP과 위 조작 순서/시점을 전달한다.

아이폰 발열/배터리는 시작·종료 상태와 충전 방식도 함께 기록하면 비교에 도움이 되지만,
한 번의 로그로 열/전력 개선을 입증하지 않는다. 앱 로그로 폰 내부 상태를 직접 읽지 않는다.
원시 ZIP에는 기존 APP/RX/input 정보가 있을 수 있으므로 ignored build/device-logs에 보관하고
사용자 동의 없이 GitHub에 올리지 않는다.

기존 r31 ZIP을 새 분석기로 확인: 속도/RPM/외기온도 경로와 여러 미식별 D0 selectors 관측.
미식별11/00~04,43/54,4C/41 등을 타각/방향으로 추정하지 않고 새 시험과 코드 경로로 대조한다.

## 검증/재개

PC 관련62시험 통과. Ubuntu native/ARM 및 IMG/Linux full-tree 결과는 릴리즈 verification을 참조.
초기 Ubuntu 시험에서 worker의 시작 sampling 경합이 드러나 초기 snapshot 후 periodic 시작을 지연했다.
최종 native fixture는 실제 iio:device0 조도 속성 snapshot과 serial device open0을 검증한다.
빌드/회귀 성공은 실기 센서 식별/CarPlay 송신/CAN 업데이트 성공이 아니다.

다른 PC: r33 소스/릴리즈 → HANDOFF → 이 문서. 이전 r32는 유지하고 실패 빌드도 삭제하지 않는다.
