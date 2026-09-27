# ID6 v4 후보 — 2026-09-27

## 이번 사용자 실차 보고 / Git 동기화

- 기존 23,851,580-byte v3는 파티션 크기 제한으로 설치되지 않았다.
- 경량화 이미지 설치는 성공했지만 Bluetooth가 작동하지 않았다고 보고했다.
- GitHub `fix/ota-png-size`의 `91182c6`까지 확인 후 로컬 작업 브랜치에 병합했다.
  병합 커밋 `90dd677`. `main` 병합/강제 push는 하지 않았다.
- 정확한 파티션 용량은 측정되지 않았다. 알려진 OTA 크기 **20,689,468 bytes**를
  보수적인 wrapped IMG 상한으로 사용한다. 크기가 작아도 Bluetooth 정상 동작을 보장하지 않는다.
- compact를 기존 v3 트리와 비교: 차이 175개는 모두 PNG, `libzkgui.so` SHA-256은
  양쪽 `502a9e35b6f629f8096956b2b69ab2ca3a9a843dd5439534f9c7d9c6eac71044`로 동일하다.
  PNG 경량화가 Bluetooth 실행 코드를 변경한 것은 아니다. UI 문제/OTA 기반 호환성 등은
  별도 실차 진단이 필요하다.

## 변경 내용

- `mods/id6_v4.py`: v3와 분리된 새 빌더. 보관 OTA 기반, 기존 화면 끄기/안전한 진단 유지.
- 홈 5열: 8개 기능과 순서 유지, 첫 페이지 5개 + 둘째 3개.
  카드 320×470, pitch 366, 간격 46px (이전 30px).
- 카드 제목/설명 한글화. 제목은 이미지의 고정 위치에 렌더하고 native item text는 비운다.
  기기 폰트/정렬로 제목이 아래로 내려가는 경로를 제거한다. 번역은 홈 카드에 고정되며
  시스템 언어를 바꿔도 홈 카드 글자는 한글이다.
- Bluetooth 설정/전화/연락처/통화/BT 음악의 모든 해상도 FTU를 OTA 원본으로 복원한다.
  widget ID, 값, 동작, 위치는 원본과 동일하다. 공유 이미지 경로만 `bt-stock/`으로 격리하여
  다른 ID6 페이지를 건드리지 않는다. 이미지 내용은 원본과 byte-identical하다.
  OTA 자체의 누락된 디자인 참조는 그대로 둔다.
- `mods/id6_grid.py`: OTA의 iDrive 회전 4개 분기표를 검증 후 5열 선택/페이지 동기화 처리.
  32개 분기 항목, 두 페이지 상태를 ARM 에뮬레이터에서 검증한다.
  다른 OTA에 무조건 적용하지 못하도록 원본 instruction과 widget offset을 검사한다.
- 그림/배경은 기존 승인 atlas를 유지하고 제목 띠/아이콘을 조정했다.
  **BMW 순정 리소스를 추출한 것이 아니며 픽셀 단위 동일 재현은 아니다.**

## 재현 및 Ubuntu

```powershell
py -3.12 -m tools.bootstrap_workspace
py -3.12 -m pip install -e ".[dev]" -r requirements-dev.txt
py -3.12 -m mods.id6_v4 build/id6-v4-tree build/id6-v4-preview
py -3.12 -m pytest tests/test_id6_v4.py tests/test_id6_v3.py tests/test_menu_port.py -q
```

Linux는 NanumGothic/NotoSansCJK 또는 `ID6_KOREAN_FONT` 경로가 필요하다.
Windows 기본은 맑은 고딕. 폰트에 따라 리소스 hash가 달라질 수 있다.

사용자가 Ubuntu를 직접 실행한다. 공유 폴더의 새 v4 디렉터리에 `tree/`,
`tools/build_id6_v4_user.sh`, `tools/build_canbus_diag_vm.sh`,
`tests/test_diagnostics_v3.py`, `mods/diagnostics_v3.py` (mods/ 하위 유지)를 복사한 뒤:

```bash
bash /home/user/Shared/id6-v4-20260927/build_id6_v4_user.sh
```

`ID6_V4_UBUNTU_BUILD_OK`와 `KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK`를 확인한 뒤 호스트에서:

```powershell
py -3.12 -m zkfw wrap C:/Shared/id6-v4-20260927/id6-v4-final.sqfs build/UI-ID6-v4.img --max-bytes 20689468
py -3.12 -m zkfw unpack build/UI-ID6-v4.img build/id6-v4-verified
py -3.12 -m tools.verify_release_tree build/id6-v4-verified build/id6-v4-r3/manifest.json
```

최종 IMG는 Linux 검증/크기 제한/재추출 전체 hash 비교가 끝나기 전 배포 완료가 아니다.
`zkfw pack`으로 설치 이미지를 대체하지 않는다. 자동 플래시하지 않는다.

## 아직 해결됐다고 말할 수 없는 것

- UI rollback은 Bluetooth 원인 확정이나 복구 보장이 아니다. 실제 RX/시스템 로그 필요.
- 새 5열 iDrive의 실제 터치/회전/페이지/뒤로/서브메뉴 왕복은 실차 확인 필요.
- 전조등 지연/조도 전환 및 CAN 업데이트 0% 문제는 그대로 미해결.
- 사용자가 언급한 최신 글자 밀림 첨부 이미지는 이번 메시지에서 확인되지 않았다.
  새 사진 수령 후 실기 렌더와 정적 preview를 대조해야 한다.

## 이번 로컬 검증 결과

- 최종 후보: `build/id6-v4-r3-tree`, 미리보기/manifest: `build/id6-v4-r3`.
- `tests/test_id6_v4.py tests/test_id6_v3.py tests/test_menu_port.py`: **104 passed**.
  이 중 64개는 실제 새 ARM 페이지/선택 코드의 전환 검사다.
- 전체 non-slow 검사 중 273 passed / 6 skipped / 10 deselected / 1 failed였고,
  실패는 원본 OTA 테스트 fixture에 ID6 전원 배경이 없는 경우였다.
  배경 존재 검사로 수정 후 위 104개를 재실행해 모두 통과했다.
  수정 후 전체 suite를 다시 실행했다고 주장하지 않는다.
- 최종 후보 자체의 Bluetooth 32개 layout 속성과 원본 이미지 133개 내용 일치 확인.
- 최종 후보 library가 새 grid + 기존 bounded diagnostics/RX patch와 일치함을 확인.
  CAN ACK 거부 처리 원본 instruction은 유지된다.
- `C:/Shared/id6-v4-20260927/tree`에 staged; manifest 1,147개 파일 전체 hash 일치.
  Ubuntu 실행/최종 IMG 크기/실기 설치는 아직 확인하지 않았다.
- 미리보기는 실제 트리 PNG/FTU 정적 렌더이며 실차 캡처가 아니다.
