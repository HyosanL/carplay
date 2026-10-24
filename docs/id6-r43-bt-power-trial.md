# r43 — BT 전원 스위치 시험 설치판 / 설정 조그 빈 블록 수정

## 설치 파일과 확인 범위

`build/id6-r43-20261024-144013-fdef34/UI-ID6-r43-bt-test.img`

- 20,415,036bytes / 제한20,689,468bytes / 여유274,432bytes.
- SHA256: `bc28d427145d08c4192770edd97b7f15fab0a156030cdd21fa53b7f7c57ad9e7`.
- **실기 복구 미확인 시험판이다.**

사용자는 r41에서 BT 스위치 자체가 ON이 되지 않고 장치명/PIN도 비는 증상을 보고했다.
r31 재설치 후 정상이며, 마지막 정상 CarPlay 로그는 r36이다. 실패 r41 로그는 받지 못했다.
기존 r42는 별도로 재현한 iAP 교착 수정 후보이며 BT 전원 불능 원인으로 확정된 것이 아니다.

## 설정 UI

사진의 빈 빨간 블록은 빈 `*ConfirTextView`가 버튼 글자 위에 불투명한 선택 그림을 표시하는
구조로 재현했다. 6개 settings FTU의30개 표시를 기존 투명 중심의 제목 테두리 그림으로
바꾸고 짝 버튼 위치에 맞췄다. 버튼 텍스트/번역/ID/클릭 콜백 및 업데이트 진행 내용은 유지한다.
선택 전후 글자 영역 픽셀 동일성도 검사했다. 실제 장치 조그 입력 검증은 아직 아니다.

이전 UI 검토본의 홈·하위 메뉴 제목 테두리 수정도 포함한다. 기존 라디오 논리/콜백을 유지하고
단일 루트 표시를 실제 checked ID와 활성 슬라이드 좌표에 맞춘다. 터치·화면 끄기·연결 바로가기
선택 시 남은 테두리가 뜨지 않도록 한다. 카드를 새 테마로 재설계한 버전이 아니다.

## BT 전원 관련 변경

- 원본 BT worker의 `/dev/BT_serial` 준비 대기를 약2.5초에서10초로 연장. UI 스레드 대기 아님.
- worker의 실패 종료 또는 pthread 생성 실패를 실제로 관찰했고, FD가 없으며 OFF인 경우에만
  사용자가 스위치를 다시 누르면 **원래 bt::init**을 한 번 재호출한다.
- 살아 있는 worker, 이미 재시도 대기 중, 원인 미확정 초기 상태, 유효 FD 또는 ON에서는 중복 시작하지 않는다.
- worker 시작/종료, 스레드 생성 실패, 스위치 콜백, serial 대기 초과/open 실패,
  P1/P0 명령 종류, 실제 write 반환값, IS/ST 상태 처리 진입을 계측한다.
- 원래 `AT#P1`/`AT#P0`, 응답 파서 및 ON/OFF 판단을 유지한다. ACK/ON을 합성하거나
  라이선스·페어링을 우회하지 않는다. 서비스 강제 종료/기기 재부팅/MCU·CAN 변경은 없다.
- r42 `libiap.so` 및 기존 속도·실험 회전율 전송을 그대로 보존한다. BT FTU/daemon도 동일하다.

## 부팅 기록과 사용자 시험

정차 상태에서만 시험한다. 자동 플래시는 하지 않는다.

1. IMG 설치 후 정상 재부팅하고15초 정도 기다린다. BT 설정에서 스위치를 한 번 켠다.
2. 계속 OFF라면10초 후 한 번 더 누른다. 무한 연타/공장 초기화/페어링 삭제는 하지 않는다.
3. BT가 켜지면 CarPlay 연결을 확인한다. 실패하면 정상 확인한 r31로 복귀할 수 있다.
4. 성공·실패 모두 USB를 연결하고 설정 → **로그 종료/내보내기**를 누른다.
   이번 부팅 BT 기록은 **진단 시작을 누르지 않아도** 내보낸다.
5. USB의 `ID6-DIAG-NATIVE` 결과 ZIP을 전달한다. 주행이나 CAN 업데이트 시험은 이 확인에 필요 없다.

추가 파일: `bt-boot.log`, 이전 프로세스 기록이 있으면 `bt-boot.previous.log`,
`bt-startup-summary.txt`, `bt-processes.txt`.
`/tmp` 자동 기록은64KiB＋이전1개로 제한한다. `/proc`는 최대256개 PID의 comm만 확인하여
blink/lylinkapp 이름과 PID만 출력한다. PIN/장치명/주소/라이선스/명령 페이로드를 남기지 않는다.
`on_before`는 원본 명령 실행 전 상태다. IS/ST 호출 횟수는 휴대폰 페어링 성공의 증거가 아니다.
요약의 fd/worker와 이벤트70~79를 함께 판단해야 한다. 기록이 없다는 것만으로 BT 하드웨어
고장을 단정하지 않는다. 부팅 기록은 전원 차단 전 내보내야 한다.

## 검증과 재현

- 관련 회귀 **1,479 passed / skipped0**.
- ARM10개 hook×FD 유/무, errno/플래그/FPSCR/스택 보존 및 원래 명령 재실행,
  재시도 결정0/1/2와 원본 init 호출 검증. 외부 서비스/하드웨어는 stub이다.
- Ubuntu C: 기존 홈 UI, 새 루트 선택 표시, BT 상태/명령 메타데이터·용량 제한,
  시작 없이 내보내기, 기존 진단/화면 깨우기 harness 통과. 원본 BT 서비스 자체 실행 시험 아님.
- 실제 Linux mksquashfs(xz,128KiB), read-only kernel mount/full-tree diff,
  zkfw wrap 후 최종 IMG 재추출 **2,153파일 전체 SHA256** 검증 통과.
- 기존 r42 대비 GUI/helper2개＋main FTU464개＋settings FTU6개만 변경. 추가/삭제 파일 없음.
- 설치·실차 BT/조그/CarPlay 복구는 미검증. CAN0% 및 독립 조도 주야간 전환도 미해결.

재현: r42 검증 트리를 `tools/prepare_id6_focus_candidate.py`의 BASE 위치에 준비하고,
기존 SSH host key가 확인된 로컬 Ubuntu에서 암호를 환경 입력으로만 전달하여
`python -m tools.build_id6_r43` 실행. 이후 `python -m tools.package_id6_r43 BUILD_PATH
--pytest-report build/r43-final-junit.xml`. 암호/VM 디스크/원본 실차 ZIP은 커밋하지 않는다.

릴리스 메타데이터: `releases/id6-v5-r43/verification.json`, `manifest.json`,
`regression-junit.xml`, `ubuntu-ui-build.log`. 미리보기는 정적 리소스 렌더링이며 실기 캡처가 아니다.
