# r46 — 조그 좌우 밀기 / BT 복구 확인 / 한 번 자동 진단

## 이번 실차 ZIP의 결론

- 사용자가 r45에서 BT 연결 및 CarPlay 진입을 보고했다. 실제 부팅 기록도 FD91,
  AT#P1 전송, IS ON 처리1회, write 반환10회로 r43의 FD=-1 대기 실패와 구분된다.
  원본 ON 저장 명령 직전에는 `mov r3,#1`이 있다(13e454→13e464).
- 이번 ZIP은21파일/비압축8,202bytes. coverage의 `session_start_epoch=0`, RX는
  `RX unavailable: start recording before collecting CAN/app traffic.`이다.
  일반 진단이 시작되지 않았으며 events/iAP/CarPlay speed·yaw status가 없다.
- 따라서 사이드브레이크 해제→R→D→P→좌끝→우끝→중앙→사이드브레이크 설정의
  연속 수신 및 CarPlay 송신/폰 활용을 이 ZIP으로 확인했다고 말하면 안 된다.
- vehicle-yaw48byte에는 마지막 word540, gear31, flags4만 남았다.
  angle-valid뿐이며 speed/confirmed-gear가 유효하지 않은 단일 snapshot이다.
  실제 단위/영점이나31=P를 확정하지 않는다. 기존 사용자 확인34=P/32=R/33=D 보존.
- r45 export에는 vehicle-speed.bin 자체를 복사하는 항목이 없으므로 ZIP에 없다는 것만으로
  기기에서 그 IPC 파일이 생성되지 않았다고 단정하지 않는다.
- 원본 ZIP은 ignored `build/device-logs/20261024-r45-bt-carplay/`에만 보관한다.

## 좌우 밀기 식별과 구현

회전46/47과 물리 틸트는 별개다. 다음을 대조했다.

- [Autohome2 원본 실험 코드](https://github.com/Autohome2/idrive-controller/blob/07e5f12a20a750fc8e3084176d7d633c99cd31f7/non%20library%20demo/idrive_7button_controller_demo/idrive_7button_controller_demo.ino):
  CAN267 byte3의81/82=좌,21/22=우,11/12=위,41/42=아래.
- [egisz 원본 구현](https://github.com/egisz/bmw-idrive-keyboard/blob/9114fd4e76cd6d1f152eb45d061f1d51ba64ed4b/idrive-kbd.py)도81=좌/21=우 주석 및 위/아래를 대조 가능.
- 보관 CAN267 실제 dispatcher295c→31be: byte3 high nibble80→key43,
  20→44,10→41,40→42. state20002b6c+20에 저장.
- 실제 emitter3e54는 D0 payload `4b 81 00 KEY 31`(press),30(release)를 만든다.
  `python -m tools.audit_idrive_tilt`는 원본 Thumb 명령을 실행하고 큐만 fixture로 대체한다.
  이 보관본이 설치 CAN44와 같다는 뜻은 아니다. 설치 후 틸트 키 수신 확인은 남아 있다.

`mods/id6_tilt.py`는 원래 활성 앱/전환 guard 뒤의 settings26b300와 main22aa70에만 연결한다.
native85는 D0/4b81/종류0/키43·44/phase30·31만 처리한다. 회전·중앙누름·위아래는 원래 경로.
같은 키를 누르고 있는 동안 중복 동작하지 않고 release에서 다시 허용한다.
화면끄기 중 또는 홈 slide가 숨겨진 하위 화면에서는 홈 페이지를 넘기지 않는다.

- 설정 오른쪽 밀기: 좌측에 있을 때 원래 해당 탭의 우측 진입 분기로 연결한다.
  우측에 이미 있으면 소비만 하며 선택 항목을 실행하지 않는다.
- 설정 왼쪽 밀기: 우측에서 원래 뒤로 경로. 편집 중이면 먼저 편집 취소,
  다음 왼쪽 밀기에서 좌측 탭으로 복귀한다. 좌측에서 다시 왼쪽 밀어도 앱을 벗어나지 않는다.
- 시스템의11항목 회전/중앙누름, 실제 버튼 콜백 및 기존 업데이트·초기화 확인 절차 보존.
- 홈 좌/우 밀기: 기존 화면 화살표의 native30/31로 페이지 전환.
  현재 메뉴 index0/3, checkedID22001/22004, 루트 선택 프레임45를 함께 맞춘다.
  끝 페이지에서 범위를 벗어나거나 보이지 않는 메뉴를 누르는 상태를 만들지 않는다.
- 현 기기의 primary settings/mainActivity 경로 대상. 모든 해상도 전용 Activity를 교체한 것은 아니다.

## 로그 누락 방지

첫 실제 BT IS ON 처리에서 worker에 자동 수집 요청을 한 번 예약한다.
UART 응답 경로에서는 파일 순회/수집 초기화나 추가 UART 열기를 하지 않는다.
작업 스레드에서 기존 진단 시작 루틴을 실행한다.

- 프로세스당 한 번, 최대600 monotonic초. RX와 사건 각4MiB/직전 세션1개 제한 유지.
- 수동 시작/종료를 먼저 선택했으면 자동 요청은 실행되지 않는다.
  종료/타임아웃 후 다음 IS가 와도 자동으로 재시작하거나 기존 기록을 지우지 않는다.
- USB가 없어도 /tmp에서 제한 수집. 종료/내보내기 시 USB로 복사.
- coverage에 capturing/auto_capture_claimed/manual_capture_decided 및 session0의 의미를 추가.
- JOG_TILT에 문맥/키/방향만 기록. CarPlay·기어·조향·라이트는 기존 bounded RX/iAP 진단 사용.
- 자동 수집을 추가해도 타임아웃 전에 재현하려면 **수동 진단 시작→조작→종료/내보내기**가 확실하다.

## 검증과 배포

최종 IMG 경로·SHA·크기·회귀 수는 `releases/id6-v5-r46/verification.json`을 따른다.
기본 비교는 r45이며 GUI/helper 두 파일만 바뀌어야 한다. UI/BT daemon/libiap 등2,151파일 유지.
정상판 root:root0770, 실제 Linux xz128KiB, 읽기전용 kernel full-tree 및 최종inode/hash gate 필수.
ARM 입력 어댑터와 원본 CAN decoder/emitter 시험, Ubuntu 틸트/자동진단 harness를 추가했다.
이는 실제 조그 동작 또는 아이폰 내비 활용 확인이 아니다. 자동 flash/main merge 없음.
CAN0% 및 독립 조도 전환은 이번 수정으로 해결하지 않았다.

설치 후 정차: BT/CarPlay 확인→진단 시작→기존8단계＋설정 좌우/홈 좌우 밀기→종료/내보내기.
조향 끝 위치를 유지하거나 주행하며 화면을 조작할 필요는 없다. ZIP은 비공개로 전달한다.
