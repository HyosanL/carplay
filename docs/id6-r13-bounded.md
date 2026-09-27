# ID6 r13 — 종료 가능한 진단 수집

## 검증된 최종 이미지

- `C:/Shared/id6-v5-r13-final/UI-ID6-v5-r13.img`
- 17,818,172 bytes; 상한 20,689,468 bytes 대비 2,871,296 bytes 여유.
- SHA256: `bdc9bc541f5b6b78476790ae8996858ad5f660dff79b522fa3c4463ba160d2cb`
- Ubuntu 실제 mksquashfs xz/128KiB, 읽기 전용 커널 마운트/전체 트리 비교,
  wrap 및 재추출 1,570파일 SHA256 검증 통과. 원격 빌드 종료 코드 0.
- Ubuntu 셸 수명주기 테스트 10개 통과. ARM 화면/밝기/RX/게이지 테스트 261개 통과.
- 전체 Windows 회귀: 560 passed, 16 skipped, 10 deselected. POSIX 전용 테스트는
  Windows에서 제외되며 이번 Ubuntu 빌드의 10개 진단 테스트로 별도 검증했다.
- r12 대비 실제 트리 변경은 `lib/libzkgui.so` 하나이며 UI 파일은 동일하다.
- 빌드 로그: `C:/Shared/id6-v5-r13-final/id6-v5-build-20260928-074103.log`.
- 차량에는 설치하지 않았다. 실제 하드웨어 동작은 아직 미확인.

r12 UI, 화면 끄기, 밝기, 속도/RPM 변경 유지. 진단 스크립트만 보완.

- 2580: 기존 수집을 중단하고 RX 로그를 새로 시작. 직전 RX 파일 1개 보관.
- 2582: 수집 중단 후 USB 내보내기. 자동 종료 후에도 내보내기에 사용.
- 10분 또는 약 4MiB에서 자동 중단. native 기록 자체도 4MiB 상한 유지.
- 재시작한 수집을 이전 타이머가 중단하지 않도록 세션 토큰 검사.
- 시작/종료/내보내기 제어 잠금. 처리 중 다시 누르면 중복 명령 무시.
- 같은 수집 건은 동일 USB 폴더를 갱신. 새 수집 건은 새 폴더.
- USB당 기존 ID6-DIAG 폴더 8개 이상이면 새 내보내기 거부. 자동 삭제 없음.
  기존 폴더를 PC에 옮긴 뒤 2582 재시도. /tmp 로그는 재부팅 시 사라질 수 있음.
- 내보내는 각 로그 파일은 8MiB로 제한. RX 현재/직전 파일은 각각 최대 4MiB.
- 2580의 즉시 내보내기는 시작 상태 확인용. 재현 후 2582로 최종 자료 수집.

후보: `build/id6-v5-r13-final-tree`, 공유 폴더 `C:/Shared/id6-v5-r13-final`.
Ubuntu 빌드는 `bash /home/user/Shared/id6-v5-r13-final/build_id6_v5_user.sh`.
최종 출력은 `UI-ID6-v5-r13.img`. Linux mksquashfs / 커널 비교 / wrap / 재추출 SHA256
검사를 통과해야 사용한다. 상한 20,689,468 bytes 초과 시 중단한다.

CAN 원본 전체 및 송신 전체의 기록은 아니다. 칩이 앱으로 전달한 RX를 기록한다.
CAN 0% 업데이트 및 조도 문제는 미해결. 실차에서 로그/화면 끄기/밝기 확인 필요.
