# ID6 r14 — 순환 로그 보관 / 다른 PC 인수인계

이 문서와 `releases/id6-v5-r14/`가 이전 r13 이하 설명보다 우선한다.

## 검증 결과

- 최종 IMG: **17,822,268 bytes**, 설정 상한 대비 **2,867,200 bytes 여유**.
- SHA256: `98a7e3e2666f206a22baea877ca3d1dce4533592a37aa726d3b3239edd8aa557`.
- Ubuntu Linux xz/128KiB 빌드, 커널 읽기 전용 마운트/full diff, 최종 IMG 재추출
  1,570개 파일 SHA256 검증 통과. 원격 빌드 종료 코드 0.
- 실제 Ubuntu 진단 셸 테스트 15개, 최종 라이브러리 명령 연결/런타임 테스트 112개 통과.
- 전체 Windows 회귀 560 passed / 21 skipped / 10 deselected. POSIX 진단 검사는 Ubuntu에서 별도 수행했다.
- 캐시 없는 별도 체크아웃에서 bootstrap → 소스 빌드를 다시 실행해 1,570개 파일 해시가
  배포 manifest와 모두 일치했다. 그 체크아웃에서 런타임/게이지 261개와 패키지/레이아웃
  4개 테스트도 통과했다. 같은 Windows·폰트 환경에서의 재현 검증이다.
- 차량에는 자동 설치하지 않았으며 실차 동작은 여전히 미확인.

## 로그 동작

- 2580: 새 수집 시작, 직전 RX 로그 한 개 보관, USB 시작 상태 내보내기.
- 2582: 수집 종료 후 내보내기. 10분 또는 약 4MiB에서도 자동 종료.
- 동일 수집 건은 같은 USB 폴더를 갱신한다.
- 보관 기준: USB마다 인식 가능한 ID6 로그 **최대 8회분 / 합계 128MiB**.
- 새 내보내기 전에 최대 32MiB를 예약하므로 실제 보관량은 128MiB보다 작을 수 있다.
- 여유 공간 40MiB 미만일 때도 오래된 완료 로그부터 정리한다.
- 이름의 날짜/시간 순서로 정리한다. 기기 시계가 역행하면 실제 수집 순서와 다를 수 있다.
- 현재 내보내기, 미완료 폴더, 링크, 하위 폴더, 알 수 없는 파일이 섞인 폴더는 삭제하지 않는다.
- r14 소유 표시 또는 r13 보고서/완료 서명 및 파일 목록이 일치하는 폴더만 인정한다.
- 디렉터리 재귀 삭제를 사용하지 않는다. 알려진 로그 파일만 지우고 빈 폴더를 제거한다.
- 보호된 자료뿐이거나 다른 USB 파일 때문에 공간이 부족하면 안전하게 내보내기를 거부한다.
- 자동 삭제된 로그는 복구를 보장하지 않는다. 중요한 진단은 PC에 따로 보관한다.
- CAN 원본 전체나 송신 전체는 아니다. CAN 칩이 앱으로 전달한 RX만 기록한다.

## 현재 산출물

- Windows 최종 공유 폴더: `C:/Shared/id6-v5-r14-release` (`r14-final`은 중간 검증본)
- 최종 IMG: `UI-ID6-v5-r14.img`
- 로컬 앱 트리/미리보기: `build/id6-v5-r14-final-tree`, `build/id6-v5-r14-final`
- UI·스크린오프·최저밝기·계기판은 r13과 동일. 진단 라이브러리만 변경한다.
- 원본 OTA 기준: T113-01-02-20260910-01.
- 크기 상한 20,689,468 bytes는 알려진 OTA 크기이며 실측 파티션 용량이 아니다.
- Linux 빌드 성공과 실차 동작 성공은 다르다. CAN 업데이트 0% 및 조도 전환은 미해결.

## 다른 PC에서 이어가기

```powershell
git clone --branch codex/canbus-update-investigation https://github.com/HyosanL/carplay.git
cd carplay
py -3.12 -m pip install -e '.[dev]' -r requirements-dev.txt
py -3.12 -m tools.bootstrap_workspace
```

이 폴더를 Codex 프로젝트로 연결한 후 `AGENTS.md` → `docs/HANDOFF.md` → 이 문서를 읽는다.
`releases/id6-v5-r14/`에 설치용 IMG, 해시 manifest, 빌드 로그 및 전체 미리보기가 있다.
기존 이미지의 정확한 파일 트리를 복원하려면:

```powershell
py -3.12 -m zkfw unpack releases/id6-v5-r14/UI-ID6-v5-r14.img build/id6-v5-r14-final-tree
py -3.12 tools/verify_id6_tree.py build/id6-v5-r14-final-tree releases/id6-v5-r14/manifest.json --extracted
py -3.12 -m pytest -m 'not slow' -q
```

소스에서 재생성하려면 새 경로로 `python -m mods.id6_v5 build/new-tree build/new-preview`.
한글 폰트는 Windows 맑은 고딕 또는 `ID6_KOREAN_FONT` 환경변수로 지정한다.
다른 폰트/라이브러리 환경의 PNG 바이트 동일성은 보장하지 않는다.
Ubuntu 준비: `python -m tools.stage_id6_v5 build/new-tree build/new-preview C:/Shared/new-build`.
Ubuntu에서 `bash /home/user/Shared/new-build/build_id6_v5_user.sh` 실행.
실제 Linux mksquashfs(xz/128KiB) → 커널 읽기 전용 마운트/full diff → wrap → 재추출 해시를
모두 통과해야 한다. `zkfw pack`으로 설치 이미지를 대체하지 않는다.

다음 작업은 주차 상태에서 2580→문제 재현→2582, 스크린오프/최저밝기/BT 실차 검증이다.
실차 로그는 `build/device-logs/`에 로컬 보관하고 개인정보를 제거하기 전 업로드하지 않는다.
접속 비밀번호, VM 디스크, 실차 원본 로그는 저장소에 넣지 않는다.
