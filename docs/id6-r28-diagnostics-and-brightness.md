# ID6 r28 — CAN/주야간 진단 및 최대 밝기 확인

## 시작 방법 / 사실 정정

사용자가 받은 실제 USB 로그는 설정의 ‘진단 로그 시작’ 버튼으로 만들었다.
2580이 작동하지 않았다는 보고를 유지한다. 과거 STATUS의 ‘2582’는 공통
종료 action 2의 고정 문구였으며 실제 입력 방식의 증거가 아니었다.
새 버전은 설정 버튼 → 재현 → 종료/USB 내보내기 버튼을 기준으로 안내한다.

## 최대 밝기

순정 settings.ftu의 일반/주간/야간 BrightnessSeekBar max는 모두 60이다.
OTA onProgressChanged 경로 0x273674는 UI 값에 0x28(40)을 더하고
0x1214e0 sys::setting::set_brightness로 전달한다. +/- 라디오 경로
0x26d94c 및 0x26d9c0에서도 40을 더한다. 마지막 0x121554 호출은
BrightnessHelper::setBrightness(int)이다. 따라서 슬라이더60은 이미 SDK100 요청.
runtime_v5는 바닥40→38,41→40만 바꾸며100은 그대로 전달한다.
100을 넘는 지원 범위/전기적 안전성은 확인되지 않아 상한은 올리지 않았다.
LCD 자체 최대 휘도라고 단정하지 않는다. 존재하는 백라이트 sysfs의
brightness/actual_brightness/max_brightness/bl_power는 USB 스냅샷에 추가한다.

## 수집 범위

- parseProtocol 진입의 채널/길이/수신 원문. 기존 channel5 필터 전에 포착하되
  원래 필터/파싱은 유지. FRAME_SKIP이면 누락을 숨기지 않는다.
- sendProtocolTo의 채널/type/길이/payload. 패킷 번호/offset으로 청크 재조립.
- 실제 UartContext::send 분기 0x1189e4(열림 여부),0x1189f8(write 반환과
  예상 길이)를 기록. r0=write 반환값, r6=요청 길이. 음수일 때 errno도 확인.
  UART write 성공은 CAN 칩의 승인이나 실제 CAN 버스 송신 성공과 다르다.
- 앱 기존 Android 로그 메시지, .mce/.bin 파일 접근 경로.
- CAN 파일 검사 분기: 경로 선택/access, stream open/error/post-read,
  payload chunk count/마지막 청크 크기. MCU 파일 버전 비교 분기도 보존 기록.
- 선택된 .mce를 worker가 읽기 전용으로 재확인: 원본128byte 헤더,
  선언/실제 payload 길이, payload additive checksum. 최대8MiB까지 검사하며
  초과는 complete=0. 앱의 실제 읽기 결과는 분기 로그와 함께 해석한다.
- 업데이트 timer 등록/해제, timer 발화(1~13), mcu_/can_/update UI 상태 키.
- 밝기·야간모드·화면/백라이트 요청, 1초 SDK 밝기 변화, overlay blank/wake.
- 시작/종료 시각, 사건 순번, 누락·잘림 카운트, 시간/용량 제한 종료 이유.

CAN ACK/8D는 raw 수신을 PC 도구로 판독한다. D0 43/5C/03의 의미는 미확정.
무응답은 capture_issues, coverage.txt와 시간 범위를 확인한 뒤 해석한다.
CAN 칩이 앱에 전달하지 않는 원시 차량 CAN/조도는 기록할 수 없다.
추가 계측이 CAN 업데이트0%나 조도 기반 즉시 전환을 고친 것은 아니다.

## 안전 / 제한 / 증거

최대600초, RX/events 각각4MiB, 현재/직전 세션 한 개씩. USB는 소유권 marker가
맞는 ID6-DIAG-NATIVE 고정 최신 snapshot만 갱신. 무관한 파일은 지우지 않는다.
동시 사건 기록 충돌/쓰기 실패/파일 상한은 dropped 카운트로 남긴다.
앱 메시지는1,200자 제한, 초과 truncated 카운트. 4,096byte 초과 패킷은
FRAME_SKIP로 표시. 순번/packet/offset을 통해 누락을 탐지한다.
SDK 읽기는 실측 광학 휘도가 아니고 1초 안의 일시 변화는 놓칠 수 있다.
업데이트 파일은 읽기만 한다. 승인/거절·호환성 검사는 우회하지 않는다.
분기 계측은 GPR/CPSR, VFP d0-d7/FPSCR와 errno를 보존한다.

로컬 raw 로그/분석 보고서는 ignored build/device-logs에 보관하며 개인정보를
삭제하기 전 GitHub에 올리지 않는다. 릴리즈에는 시험용 실제 로그를 넣지 않는다.

## 빌드 / 재개

현재 prepare/build 스크립트가 diagnostic_events=True와 R28 marker를 요구한다.
Python/ARM 에뮬레이션, Ubuntu C mock harness, ARM helper 빌드를 확인한다.
Linux mksquashfs xz/128KiB → read-only kernel mount/full-tree diff → wrap →
최종 IMG 재추출 전체 해시 검사 후 배포. 설치/실기 계측 확인은 별도이다.
releases/id6-v5-r28/verification.json 및 manifest에서 최종 수치/해시를 확인한다.

다른 PC에서는 codex/id6-r28-release-20261009 또는 id6-v5-r28에서 이어간다.
`python -m tools.analyze_id6_events build/device-logs/.../id6-events.log`로 오프라인
판독. 실행/기록에 2580/2582 입력을 요구하지 않는다. main 변경/자동 flash 없음.
