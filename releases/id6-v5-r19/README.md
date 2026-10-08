# ID6 v5 r19 — 실기 검증 전 릴리즈

홈 3+3 메뉴, 1920×720 기준 카드 550×600 / 상하 여백 60px / 카드 간격 60px.
원본 ID6 좌우 화살표, 카드 내부에 배경 가로선이 겹치지 않는 레이아웃.
차량 선택 F20/F30/F48/G01/G20/G30, 화면 끄기 카드, 네이티브 진단 helper 포함.

## 다운로드 파일

- `UI-ID6-r19.img`: 기기 업데이트용 이미지. 자동 설치하지 않는다.
- `.img.sha256`, `manifest.json`: 이미지와 1,611개 파일의 SHA256, 출처/검증 결과.
- `ubuntu-build.log`: 실제 Linux mksquashfs xz/128KiB 및 읽기 전용 mount/full-tree diff.
- `ID6-r19-previews.zip`: 풀고 `gallery.html`을 열면 홈/하위 화면 전체 미리보기.
- `ID6-r19-verified-tree.zip`: 검증된 파일 트리. 다른 PC에서 PSdZData 없이 동일 이미지를
  다시 패키징하는 기반이다. 생성기에서 새 원본을 추출하려면 별도 로컬 PSdZData가 필요하다.

소스는 릴리즈 태그 또는 `codex/id6-r19-release-20261009` 브랜치를 사용한다.
`docs/HANDOFF.md`와 `docs/id6-r19-device-candidate.md`부터 읽는다.
원본 전체 PSdZData, VM 디스크, 비밀번호, 개인 장치 로그는 포함하지 않는다.

## 재패키징 / 검증

새 클론에서 Python >=3.12, `python -m tools.bootstrap_workspace` 및 개발 의존성을 준비.
verified-tree ZIP을 별도 디렉터리에 풀고 실제 Ubuntu에서
`bash tools/build_canbus_diag_vm.sh <tree> <output.sqfs>`를 실행한다.
이 스크립트의 read-only kernel mount/full-tree diff 성공을 확인한 뒤
`python -m zkfw wrap <output.sqfs> <output.img>`를 사용한다 (`--help`로 인자 확인).
최종 IMG 크기는 20,689,468 bytes 이하이어야 한다. 최종 재추출 후
`tools.verify_release_tree`로 manifest 전체 SHA256을 확인한다.
`zkfw pack`만으로 만든 이미지는 배포하지 않는다.

## 한계 / 장치 확인 순서

PC/Ubuntu 검증은 장치 성공의 증거가 아니다. 이 버전은 prerelease다.
화면 끄기는 검정 오버레이+밝기 1이며 백라이트 전원 차단이 아니다.
suspend/reboot/밝기 0을 호출하지 않는다. 탭으로 이전 밝기 복원을 요청한다.
로그는 2580 시작 / 2582 종료·USB 내보내기 또는 설정 버튼으로 실행.
10분/약 4MiB로 제한되며 최신+직전 RX를 유지한다. 기존 r14 USB 로그는 보존한다.
CAN 칩이 필터링한 조도/raw CAN은 앱에서 수집할 수 없다. 조도 즉시 전환은 미해결.
USB 로그 폴더 생성, 부팅 로고 없는 탭 깨우기, 차량 선택 재시작 후 유지를 실기에서 확인해야 한다.
NBT 전체 HMI 엔진/모션과 완전히 동일한 포팅이라고 주장하지 않는다.
