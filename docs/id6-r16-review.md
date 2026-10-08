# r16 검토 후보 — 2026-10-08

**사용자 거절:** 커뮤니티 홈 그림 복귀는 요청과 다르다. 생성기는 중단됨.
현재 원본 확보 상태와 재개 조건은 [원본 재검색 기록](id6-original-source-audit.md) 참조.

**설치용 릴리스가 아니다. r14 실차 실패는 해결 확인 전까지 유효하다.**

## 현재 결과

- `build/id6-r16-review-final-tree`: 4+4 카드, 커뮤니티 원본 그림과 ID6 원본 음악 커버,
  네이티브 로그/블랭킹 수정 후보가 들어 있는 트리.
- `build/id6-r16-review-final/gallery.html`: 실제 FTU/PNG 정적 미리보기. 실차 화면이 아니다.
- 최저 밝기 40→38 및 41→40의 제한된 보정, 속도/RPM 수신 패치는 유지.
- 134개 FTU에서 기존 위젯 ID·caption·visible·touchable·checked 보존을 비교 확인.
- 기존 관련 회귀 테스트 402개 통과. 네이티브 로더/화면 상태 테스트는 추가 후 10개 통과.
- Linux ASAN/UBSAN 네이티브 하네스 통과: 시작/종료, 600초 종료, 밝기 복원,
  공백 USB 마운트, 출력 4MiB 제한, 외부 파일 symlink/알 수 없는 소유권 보호.
  VirtualBox Shared 자체는 symlink를 지원하지 않아 해당 테스트는 게스트 `/tmp`에서 실행.

## 원본 자료의 정확한 범위

https://github.com/FarazzShaikh/j29-supra-id6-assets

고정 commit `155702ec4ef57aae78c6212602867cf0ee5b8310`의 PNG 184개를 Git blob/SHA256으로
확인했다. `tools/fetch_id6_oem.py`로 다시 받을 수 있다. 추출 대상은 **J29/Supra NBT EVO**다.
전체 BMW UI 구현 소스나 BMW 차종별 그림 묶음이 아니다. PBX/RSVI 등의 3D scene 포맷은
해독하지 않았다. 흰색 PNG 상당수는 투명 alpha mask이며 단독 배경 화면이 아니다.

`mods/id6_oem_resources.py`는 원본 음악 커버·선택 glow를 별도 경로에 바이트 그대로
보관하고, 앱에 필요한 크기/배치에는 파생 리소스를 사용한다. 홈 그림은 커뮤니티 원본을
재사용하며 차량은 승인된 F20 LCI 그림을 유지한다. 이것을 **순정 ID6 전체 이식 완료**라고
부르면 안 된다. 권리/재배포 라이선스 미확인 원본 캐시는 ignored `build/`에만 둔다.

## 로그 변경 후보

`mods/native_id6.c`, `mods/native_id6_patch.py`: 앱 라이브러리의 실제 경로 옆에서
`libid6native.so`를 로드한다. SDK나 libc를 찾을 수 없으면 실패 반환하고 화면을 가두지 않는다.
2580 시작 / 2582 종료·내보내기는 원본 factory call site를 검사하여 치환했다.
외부 셸, logcat, USB run.sh는 실행하지 않는다. 앱에 도달한 RX만 수집하며 raw CAN 전체나
TX 캡처가 아니다. 10분 또는 약4MiB에서 중지한다.

USB 출력은 **`ID6-DIAG-NATIVE` 한 폴더의 최신 스냅샷**이다. 현재/직전 RX 각각 최대4MiB,
상태·mounts·uptime·version을 포함하여 약8.1MiB로 제한한다. 우리 ownership marker가
정확하지 않거나 symlink인 경로는 덮어쓰지 않는다. 과거 r14의 완료/불완료 로그는 삭제하지
않는다. 따라서 **과거 128MiB 보관분과 합산한 128MiB 제한은 이 후보에서 보장하지 않는다**.
신규 스냅샷이 추가로 약8.1MiB를 차지할 수 있으나 세션마다 무한정 폴더가 늘어나지는 않는다.
실패 상태는 `/tmp/id6-native-load.status`, `/tmp/id6-native-export.status`에 남는다.
현재 이 실패를 기기 화면에 직접 표시하는 기능은 없다.

## 화면 블랭킹 변경 후보

새 full-screen black Window 800016을 추가하고 UI thread에서 표시한다.
`screenOff/screenOn`, suspend, reboot API는 호출하지 않는다. 밝기0 요청 후, 새로운 touch DOWN에
저장한 밝기를 복원하고 overlay를 숨긴다. 실패하면 다음 DOWN으로 재시도한다. 자동15초 복귀는 없다.
**SDK 밝기0의 실제 패널 동작, 앱 생존, 터치 전달, watchdog 원인은 실차 확인 전까지 미확정**이다.
이것은 물리 전원 OFF 보장이나 재부팅 원인 확정이 아니다.

## 차량 선택으로 테마 메뉴 대체

사용자의 선호를 기록한다. ID6는 고정하고 차량 그림만 바꾸는 기능이 목표다.
현재 **메뉴 이름만 바꾸거나 기존 wallpaper 설정을 차종 설정으로 가장하지 않았다**.
검증된 BMW 차종별 원본과 네이티브 slide-item 그림 변경 경로를 추가 확인해야 한다.
선택값의 저장/재시작 복원도 아직 미구현이다. Supra 그림을 F20/F30 등으로 표시하지 않는다.

## 재생성 / 이어서 할 일

새 clone에서는 `python -m tools.bootstrap_workspace`, dev requirements 설치를 먼저 한다.
Linux ARM toolchain: `gcc-arm-linux-gnueabihf`. 비밀정보 없이 빌드하는 스크립트:

```sh
bash tools/build_id6_native.sh /absolute/output/libid6native.so
```

```powershell
python -m tools.fetch_id6_oem build/id6-oem-original --archive
python -m tools.prepare_id6_r16_candidate build/id6-v5-r14-final-tree build/NEW-tree build/NEW-preview build/libid6native-r16.so build/id6-oem-original
```

원본 전체 OEM scene 이식, 차종 선택, 진단 실패의 화면 표시, SDK 실차 동작 및 로그 정책 통합이
남아 있다. r16 manifest의 `release_blockers`는 Ubuntu staging을 막는다. 새 IMG를 만들지 않았고
파티션 용량 검증도 하지 않았다. 설치용 후보를 별도로 승인/준비할 때 actual Linux mksquashfs
→read-only kernel mount/full-tree diff→wrap→재추출 SHA256 검증 및 20,689,468 bytes 제한을 지킬 것.
조도 연동, CAN 업데이트0%, 추가 차량 신호 문제는 여전히 미해결이다.
