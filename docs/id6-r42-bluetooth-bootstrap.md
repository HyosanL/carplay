# r42 — Bluetooth 초기 경로 격리와 iAP 종료 교착 수정

## 실차 근거와 비교 기준

2026-10-24 사용자: r41에서 Bluetooth OFF, 켜기 불가, 장치명/PIN 공란으로 CarPlay 시험 불가.
**r31로 복구하니 정상 작동**했다고 확인했다. 단순 페어링/하드웨어 고장보다 앱 회귀를 우선 조사했다.
기존 수신 ZIP도 재확인했다. r35(C56DE5A3)와 r36(2A4564FB)에 무선 CarPlay 연결/영상 시작이 있고,
r36에는 `LYLINK_LINK_ESTABLISH wifi carplay`, `LYLINK_VIDEO_START width:1920,height:720`과 r36 계측 표시가 있다.
최근의 정상 실기 근거는 r36이며, r37 이후 송신 삽입 경로를 비교 대상으로 잡았다.
원본 ZIP/휴대폰 정보는 업로드하지 않는다.

참고: 사용자 사진의 `unknow versi`는 번역키107_version_test의 **순정 버전**이다.
Bluetooth 버전이 아니므로 이 값만으로 BT 칩/펌웨어 불량을 진단하지 않는다.

## 확인한 코드 결함과 원인 확정 범위

r36/r41의 BT FTU26개 및 `bt::power_on/off` 함수는 동일하다.
`bt::init`의 스레드 생성 경로도 같고, 다른 것은 오류 로그 call의 tracer 주소 이동뿐이다.
따라서 화면 파일 복원/페어링 삭제/공장 초기화로 해결됐다고 주장하지 않는다.

r37 이후 `libiap.so` 공용 identity/request/loop/wait/free에 송신 runtime 후킹이 추가됐다.
발견한 확정 결함은 r41의 `id6_runtime_close`가 **세션이 CarPlay인지 확인하기 전에 공용 송신 잠금을
무한 대기**한다는 점이다. 자신의 전송 callback이 동기적으로 세션을 종료해도 같은 잠금을 기다려 교착할 수 있다.
Bluetooth 등 별도 iAP 세션도 이 대기 경로의 영향을 받는 구조였다.

배포했던 r41 ARM 코드에 점유된 잠금/다른 세션 종료를 입력하면 30,000명령 동안 반환하지 않고
sched_yield를1,666번 반복했다. r42는 같은 입력에서 잠금을 기다리거나 syscall을 실행하지 않고 반환한다.
재현: `python -m tools.audit_bluetooth_bootstrap`. 원본 r41 이미지와 symbol-offset fixture를 SHA로 고정한다.

**이것은 실제로 재현한 코드 회귀이지, 차량에서 바로 그 잠금이 걸렸다는 직접 증거는 아니다.**
실패 r41의 런타임 로그가 없어 사용자 증상과의1:1 인과는 미확정이다. 원인 후보를 단정해 성공으로 표시하지 않는다.

## 수정

- Bluetooth/비CarPlay identity는 원래 transport callback으로 바로 전달한다. mode3/live parent/self 조건이 맞는
  identity에만 센서 광고를 추가한다. BT에는 C runtime·2KiB 임시 버퍼를 거치지 않는다.
- 활성 CarPlay 전에는 원래 wait/tick을 통과한다. 원래 cond_wait, callback 인수/반환/stack/LR/flags를 보존한다.
  BT 초기 구간에 새 raw syscall·IPC polling·파일 IO·전송 잠금을 넣지 않는다.
- request는 해당 활성 context만 처리한다. 다른 context의 close는 송신 잠금과 무관하게 원본 free로 통과한다.
- 같은 스레드의 전송 callback이 동기 close하는 경우 이미 보유한 잠금 안에서 승인을 취소한다.
  자기 자신의 잠금을 다시 기다리지 않는다. 전송 callback 반환 후 vendor context를 재사용하지 않는다.
- 기존 요청4/PASCD 속도와 요청5/PAGCD 실험 회전율, 최신성/기어/범위 검사, 고정 진단파일은 유지한다.
  회전율을 제거한 r36 복구판이 아니라 시작/종료 간섭을 줄인 별도 수정 후보이다.
- r41과 비교해 설치 트리2,153파일 중 **lib/libiap.so만 변경**, 나머지2,152파일은 동일하다.
  GUI/UI/네이티브 helper/MCU/CAN/기존 설정은 변경하지 않는다.

## 검증과 설치

관련 회귀 **1,427 passed, 0 skipped**. 별도 speed-only 빌드도 runtime18＋bootstrap10=28시험 통과.
원본 callback/stack24byte 이내 통과, cold boot의 추가 syscall/IO 없음, foreign close/동기 재진입 close,
기존 속도/회전율 요청·송신·종료를 실제 ARM 코드로 시험했다. 모의 syscalls/transport이며 실제 BT 무선 시험은 아니다.
Ubuntu native 수집/홈UI harness, Linux xz/128KiB SquashFS 커널 read-only mount/full diff,
`zkfw wrap` 및 IMG 재추출2,153파일 해시 검증 완료.

IMG: `build/id6-r42-20261024-102441-be83fd/UI-ID6-r42-experimental.img`.
20,443,708bytes, 상한20,689,468bytes 대비245,760bytes 여유.
SHA256 `8c4d2fe65044c032d3dc48fdc8575fb8144e4a0add911515e87f9e128799f86d`.

**Bluetooth 복구/아이폰 수신/내비 활용의 실차 성공은 아직 확인하지 않았다.**
처음에는 주행할 필요 없이 정차 상태에서 Bluetooth 켜기와 CarPlay 연결만 확인한다.
공장 초기화/등록폰 삭제는 요구하지 않는다. 실패하면 현재 정상인 r31로 복귀한다.
r41 재설치는 권하지 않는다. 자동 플래시는 하지 않으며 CAN0%/독립 조도 전환은 여전히 미해결이다.

## 다른 PC / 재현

소스는 r42 태그 또는 codex/id6-r42-bt-bootstrap-20261024. main은 변경하지 않는다.
bootstrap/개발 의존성 설치 후 `python -m tools.build_id6_r42 --base <검증된r39폴더>`.
r39 폴더에는 IMG/manifest.json/pack-tree가 필요하다. 원본 OTA는 기존 bootstrap으로 준비한다.
구형 교착 재현에는 r41 릴리스 verified-tree를 풀어 ID6_R41_REFERENCE_TREE에 지정한다.
r36 파일 비교가 필요하면 r36 verified-tree를 ID6_R36_REFERENCE_TREE로 지정한다.
r41의 로컬 compiled runtime이 없어도 `references/diagnostics/r41-bootstrap-symbols.json`의
검증된 주소/해시로 재현 가능하다. 개인 로그/VM 비밀번호/VM 디스크는 필요하지 않다.
Ubuntu localhost SSH 접속정보는 프롬프트/환경변수만 사용하고 저장하지 않는다.
