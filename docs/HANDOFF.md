# 다른 PC / Codex 인수인계 — 2026-09-23

## 0. 현재 상태를 먼저 이해할 것

- 저장소: 비공개 `HyosanL/carplay`, 작업 브랜치 `codex/canbus-update-investigation`.
  `main`은 예전 상태이며 이 작업을 main에 머지하지 않았다.
- 최우선 목표: BMW F20에서 전조등 OFF 지연과 무관하게 **외부 조도로 즉시 주야간 전환**.
  **미해결**. v3는 조도 해결 펌웨어가 아니라 UI + 화면 끄기 + 진단 앱 이미지다.
- 사용자: 한국어. 10.25인치 화면, F20 1시리즈 후기형(LCI), ID6 스타일 승인.
  홈은 4열×2페이지, My BMW는 승인된 F20 LCI 차량 그림. 하위 화면도 유지한다.
- 마지막 전달: v3 IMG 및 미리보기. 사용자가 v3를 차량에 설치했다는 보고는 아직 없다.
  실제 장치의 RX 로그도 아직 받지 않았다. PC/VM 검증과 실차 성공을 혼동하지 않는다.
- 소스·이미지·기록을 새 PC에서 바로 이어갈 수 있게 GitHub 업로드를 요청받았다.
  다음 실제 작업은 **실차 로그 수령/분석**이며, 더 예쁜 UI를 만드는 일이 최우선이 아니다.

## 1. 새 PC 시작

GitHub의 해당 브랜치를 체크아웃한다. main만 받으면 현재 파일들이 보이지 않는다.
GitHub 관련 작업은 사용자의 전역 지침대로 커넥터를 우선하며, 로컬 Git 전송이
필요한 예외에는 이유를 먼저 설명한다. 저장소 공개 전환·main 머지·강제 push는 요청받지 않았다.

Python 3.12 이상, 저장소 루트에서:

```sh
python -m pip install -e ".[dev]" -r requirements-dev.txt
python -m tools.bootstrap_workspace
python -m pytest -q -m "not slow"
```

Windows에서는 `python` 대신 `py -3.12`를 사용할 수 있다.
bootstrap은 추적된 원본 IMG를 아래 무시된 캐시 폴더로 복원한다. 기존 폴더는 덮어쓰지 않는다.

| 원본 (Git에 포함) | 복원 위치 |
|---|---|
| `references/Original Version 260309.img` | `references/ext_orig` |
| `references/User Configurated Version(UI).img` | `references/ext_ui` |
| `references/firmwares/update2607latestOTA.img` | `build/base_ota` |
| `assets/legacy-car-info/home_icon_carinfo_{n,s}.png` | `build/tree/ui/HomePage` |

이전에는 마지막 차량 타일이 `build/`에만 있어 새 clone에서 빌드가 실패할 수 있었다.
이번 인수인계에 원본 타일과 bootstrap을 포함했다. v3 UI는 이후 승인된 ID6 그림으로 대체한다.
`build/` 전체, VM 디스크, C:\Shared 자체는 업로드하지 않았다. 새 PC에서 Ubuntu는 별도 준비한다.

## 2. 바로 사용할 수 있는 산출물

`releases/id6-v3/`:

- `UI-OTA-ID6-F20-LCI-v3.img`: 23,851,580 bytes.
  SHA-256 `2bede252726da84f114f8485e75b09137a293f36b281e7e18bc38b8fd86966dd`.
- `ID6-v3-PREVIEWS.zip`: 실제 FTU/PNG 리소스의 정적 미리보기. 실기 스크린샷 아님.
- `manifest.json`: 앱 기준 버전과 트리 내 1,116개 파일의 SHA-256.
- `ubuntu-build.log`: 수정 후 셸 테스트 4개 통과와 실제 mksquashfs/커널 마운트 전체 비교 증거.

기준 앱 `T113-01-02-20260910-01`, 보관 OTA를 사용했다.
`latestOTA`는 로컬 파일명이지 향후에도 최신이라는 보증은 아니다.
community 메뉴 라우팅 + F20 ID6 UI + 700ms 화면 끄기 + RX logger + 개선된 2580/2582 포함.
**CAN 펌웨어/버전 우회/조도 임계값 변경은 포함하지 않는다.**

검증: 전체 Windows 테스트 208 passed / 6 skipped / 10 deselected.
공백 USB 경로 수정 후 관련 ARM/레이아웃 13개 재통과, Ubuntu 셸 4개 통과.
Linux xz 128KiB SquashFS read-only 커널 마운트/full diff 통과.
최종 IMG를 다시 풀어 manifest의 1,116개 파일 SHA-256/개수 일치 확인.
기존 Windows 셸 테스트 2개와 slow 10개는 이 기록에서 실행됐다고 주장하지 않는다.

GitHub 인수인계 준비 후, 기존 캐시가 없는 별도 detached checkout에서 bootstrap과
v3 빌드를 다시 실행했다. 생성된 1,116개 파일 전부가 배포 manifest와 SHA-256 일치했다.
이는 같은 Windows/폰트 환경의 clean-checkout 재현 검증이며, 다른 OS의 픽셀 동일성을 보장하지 않는다.

## 3. 전조등 연동 해결 계획 (우선순위)

### A. 먼저 앱만으로 해결할 수 있는지 판정

사용자에게 주차 상태에서 다음 데이터를 요청한다. 차량에서 테스트 중 주행하지 않는다.

1. 현재 App/MCU/CAN 버전 사진과 v3 설치 여부.
2. `2580`으로 수집 시작 → 센서를 가렸다가 밝히기/전조등 ON-OFF 증상 재현 → `2582` 내보내기.
   실제 조도를 바꾼 시각, 전조등 상태 변화 시각, 화면 전환 시각을 함께 메모한다.
3. USB `ID6-DIAG-날짜-시각-PID/`의 `t113_diag.txt`, `t113.log`,
   `logcat-snapshot.log`, `id6-log.status`, 가능하면 `so.log`를 받는다.
   `EXPORT-COMPLETE.txt`는 복사 완료 표시일 뿐 유효한 CAN 로그 보증이 아니다.
4. 수집 로그에 개인정보/기기명이 있을 수 있다. 기본 저장은 무시된 `build/device-logs/`,
   사용자 동의/비식별화 없이 GitHub에 올리지 않는다.

```sh
python -m mods.canbus_diagnostics log build/device-logs/t113.log
python -m mods.canbus_diagnostics log build/device-logs/logcat-snapshot.log
```

분석기는 CAN accepted/refused/raw status, version text, `daynight_events`, 프레임 종류 개수를 낸다.
시각 상관관계는 원본 로그와 사용자 메모도 함께 본다. 유효 프레임 0개는 무응답 확정이 아니다.
두 로그는 중복될 수 있으므로 무조건 이어붙여 이벤트 개수를 합산하지 않는다.

- 앱에 독립된 조도값이 오거나 IIO 밝기 센서가 실제 존재한다면:
  읽기 전용 값 관측으로 밝기/전조등과의 상관관계 확인 → 앱의 주야간 판단을 해당 값으로 전환.
  실측 기반 최소 히스테리시스만 사용하고 긴 지연을 다시 넣지 않는다.
  센서 누락/이상 때 기존 동작으로 복귀, 수동 밝기 설정 유지, 앱 테마와 패널 백라이트 양쪽 검증.
- 앱에 전조등 기반 0/1만 늦게 도착한다면:
  앱이 아직 받지 못한 외부 밝기를 추측해 즉시 전환할 수 없다.
  시간대 기반 전환/강제 주간은 대안일 뿐 조도 기반 목표 달성이 아니다.
  조도 원본이 어디서 차단되는지 MCU/CAN 브리지 경로를 조사한다.

현재 OTA 근거: `0x22a298` type 0x8D 분기, `0x22a8c8` 이후 값 0/1 판정,
`0x22a8f4`에서 `lk::set_link_night_mode(bool)` 호출. 독립 조도값은 아직 확인되지 않았다.
진단은 IIO `in_illuminance*`, 입력 장치 이름, 백라이트 속성을 수집한다.
이 조사만으로 센서가 반드시 있다/없다를 확정하지 않는다.
과거 분석에는 별도 물리 dim 경로 가능성도 있으므로 CarPlay 테마만 바뀌는지와 패널 밝기를 구분한다.

### B. 앱 경로가 없으면 CAN 업데이트 0%부터 정확히 진단

- 판매자 확인 원본도 0%였다. 당시 CAN 표시 `can-bm-00-bm113-hd44`는 실패 시도 전부터 존재.
- 원본 MCE는 `references/old version 20241107BM113.zip` 내부
  `20241107BM113/can_tk668_bmw.mce` (78,624 B).
  SHA-256 `00b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e`.
- 앱에 파일을 정확한 이름으로 놓아야 한다. `_0x32E`를 붙인 이름은 과거 탐색 실패 원인 중 하나다.
- OTA 로컬 파일 선택→읽기→시작 요청 경로에 현재/파일 버전 비교 차단은 발견하지 못했다.
  수신 `DE / 10 04 STATUS`의 status=0만 계속하고 nonzero는 조용히 반환한다.
  OTA `0x26b658`/`0x26b660`, 구 2603 `0x232300`/`0x232308`을 혼동하지 않는다.
- nonzero가 실제로 오면 raw 값/버전/보드와 판매자 설명을 대조해 의미부터 확인한다.
  ACK 자체가 없으면 로그 활성 여부, 파일 탐색, 시작 요청, MCU→CAN 전달을 구분한다.
- 오류를 성공으로 바꾸는 것, 날짜/보드 ID 변조는 버전 비교 제거가 아니다. 무작정 우회 금지.
  필요 시 실행 중 hd44에 맞는 펌웨어/프로토콜/복구 방법을 판매자에게 확인한다.

### C. 조도 CAN 패치는 검증 후에만

`mods/patch_canbus.py`의 0x32E byte0, <=2 night / >=4 day / 3 hold는 **실차 의미 미검증**.
현재 버전에 바로 넣거나 예전 MCE를 무작정 강제 설치하지 않는다.
업스트림 CAN 캡처가 필요할 수 있다. 앱의 UART 로그가 raw CAN 프레임을 모두 담는다는 보장은 없다.
실제 F20 LCI의 조도 필드·스케일·프레임 갱신·보드 호환성을 확인한 뒤 에뮬레이터 테스트,
복구 가능한 별도 실험본, 주차 상태 검증 순서로 진행한다. 하드웨어 연결은 사용자와 별도 협의한다.

## 4. 재빌드 (원래 PC 경로/VM에 종속되지 않는 절차)

bootstrap 이후 저장소 루트:

```sh
python -m mods.id6_v3 build/id6-new-tree build/id6-new-preview
```

출력 폴더는 존재하지 않는 새 이름이어야 한다. 폰트는 Windows Segoe UI / Linux DejaVuSans
차이로 생성 PNG/manifest가 달라질 수 있다. 정확한 배포본이 필요하면 releases의 IMG를 사용한다.

Ubuntu에서 Python 3.12+, `squashfs-tools`, `fonts-dejavu-core`와 sudo가 필요하다.
Ubuntu를 패키징 전용으로 쓰는 경우는 Python 표준 라이브러리 셸 테스트만 실행하므로
Python 3.10도 가능하다. 새 PC의 공유 경로는 자동으로 존재하지 않는다.

Ubuntu에서 repo를 직접 열거나 build tree를 공유한 뒤:

```sh
python3 -m unittest discover -s tests -p test_diagnostics_v3.py -v
sudo bash tools/build_canbus_diag_vm.sh build/id6-new-tree build/id6-new.sqfs
python -m zkfw wrap build/id6-new.sqfs build/UI-ID6-new.img
python -m zkfw unpack build/UI-ID6-new.img build/id6-new-verify
python -m tools.verify_release_tree build/id6-new-verify build/id6-new-preview/manifest.json
```

Python 환경은 sudo 아래가 아니라 일반 사용자 환경에서 실행한다. 포장/검증은 Windows로
돌아와 실행해도 된다. `tools/build_id6_v3_user.sh`는 원래 PC의 C:\Shared 배치용 래퍼이며
새 PC에서 그 파일 하나만 실행하면 모든 준비가 되는 것은 아니다. 위 상대경로 절차가 표준이다.
`zkfw pack`은 실험용 Python writer: 과거 커널 마운트 실패. 배포에 사용하지 않는다.
압축 시각 때문에 재빌드 IMG 전체 해시는 달라질 수 있다. 해당 빌드 manifest로 검증한다.

## 5. 주요 코드와 주의할 이력

- `mods/id6_v3.py`: 현재 빌드 진입점. v2 테마 + details + v3 진단 명령 + RX 로깅.
- `mods/id6_approved.py`, `mods/id6_details.py`: 승인된 그림과 FTU 배치/선택 리소스.
- `assets/id6-approved/`: 승인본·제작 atlas·프롬프트. 새로 그림을 만들 필요 없다.
- `mods/patch_screenoff.py`: ARM 후킹/타이머. v3는 `diagnostic_commands` 인자를 준다.
  기본 diag 경로는 구 USB run.sh 실행 기능이 남아 있으므로 v3 빌더를 사용한다.
- 화면 끄기: 홈의 x<160,y<100 영역 전체, 700ms. 좌상단 전원 그림은 그 영역 표시다.
  하위 화면 좌상단은 홈 이동. 백라이트 off이며 시스템 전원 종료 아님.
- `mods/diagnostics_v3.py`: 2580 캡처 최대8MiB, 2582 USB 폴더 내보내기. run.sh 실행 안 함.
  `/proc/mounts`의 공백 escape 보존은 반드시 `read -r` 사용.
  초기 `read`는 USB040space로 오해해 테스트 2개 실패했고 수정 후 Ubuntu 4개 통과했다.
- `mods/canbus_diagnostics.py`: 기존 RX logger 분기 1바이트 수정, MCE 검사, 로그 분석.
- `emu/`, `tests/test_id6_v3.py`, `tests/test_screenoff_patch.py`: 실제 ARM 바이트 검증.
- `docs/daynight-findings.md`: 상반되는 초기 가설이 섞인 역사 문서.
  "0x202 처리 없음"은 뒤에서 번복됐으며, "버전 날짜만 바꾸면 된다"도 확정 사실이 아니다.
- `docs/next-steps.md`/구 배포 문서보다 이 handoff와 v3 상태/재조사 문서를 우선한다.

## 6. 다음 Codex에게 전달할 프롬프트

> AGENTS.md와 docs/HANDOFF.md부터 읽고 이어서 진행해.
> 전조등 연동 지연은 아직 미해결이고, v3는 진단용이다.
> UI와 화면 끄기를 보존하면서 실차 로그로 앱만으로 조도값을 사용할 수 있는지 먼저 판정해.
> 없다면 CAN 업데이트 0%의 실제 응답을 분석하고, 근거 없이 버전/거절 ACK를 우회하지 마.
> 실기 성공과 PC/VM 테스트를 구분해서 보고해.
