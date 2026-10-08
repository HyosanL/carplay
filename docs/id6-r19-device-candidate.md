# ID6 r19 — 3+3 홈, 차량 그림 선택, 네이티브 진단/화면 가림

## 현재 상태

2026-10-09 추가: ID6 `widgetasset/controller_arrow`의 원본 normal/pressed 화살표를 적용.
오른쪽은 원본 픽셀 그대로, 왼쪽은 동일 그림의 좌우 반전. 첫 페이지 오른쪽 / 둘째 페이지 왼쪽.
터치 시 SDK 페이지 이동을 요청하며 iDrive 현재 선택을 0/3으로 동기화한다.
화면 가림 오버레이는 화살표보다 위에 있어 깨우기 탭이 페이지 이동으로 전달되지 않는다.
새 미리보기: `build/id6-r19-arrows-ui-draft/gallery.html` (설치용 아님).

Ubuntu 재부팅 후 SSH 접속/새 ARM helper 컴파일/native C harness 성공.
관련 회귀 111 passed. Linux mksquashfs/kernel mount/full-tree diff 및 IMG 전체 hash
검증을 통과한 후보를 GitHub prerelease로 배포한다. **실차 성공은 아직 미확인**.
최신 파일 위치·크기·SHA256은 `releases/id6-v5-r19/verification.json`을 확인한다.
과거 `build/id6-r19-*-ui-draft`는 설치용이 아니다.

## 구현

- 홈 3개씩 두 페이지: 내 차량 / 내비게이션 / 커뮤니케이션 → 미디어 / 설정 / 화면 끄기.
- 스포츠 디스플레이·사운드·화면 스타일은 **홈에서만 숨김**. 설정 내부 오디오 기능은 유지.
- 기존 화면 스타일의 OEM touch-command 그림을 화면 끄기 카드에 재사용.
- 기준 1920×720 (8:3), 카드 550×600, 카드 사이 60px, 상하 여백 각각 60px.
  카드 x=75/685/1295. 좌우 원본 화살표에 별도 공간을 확보한다.
  배경 horizon y=410, 카드 gradient는 같은 높이지만 내부의 날카로운 가로선은 제거.
  차량 underlay/선택 테두리도 실제 slide 아이콘 중심에 정렬. 다른 해상도는 비례 배치.
- 설정의 차량 그림 선택 버튼 → 기존 bgActivity를 차량 선택 화면으로 교체.
  검증된 원본 Hero F20/F30/F48/G01/G20/G30. `/mnt/extsd/id6-vehicle.txt`에 원자적 저장.
  초기화에서 옛 배경 선택을 읽는 이벤트는 저장하지 않으며, 선택 후 홈으로 돌아가면 적용.
- 화면 끄기: **검정 오버레이 + 밝기 1**, suspend/screenOff/reboot API와 밝기 0은 사용하지 않음.
  백라이트를 완전히 전원 차단하는 기능은 아니다. 터치 DOWN에 이전 밝기 복원 후
  검정 오버레이 해제. 중복 끄기는 저장 밝기를 덮어쓰지 않음. 자동 15초 복귀 없음.
- 2580/2582 및 설정의 로그 시작/종료 버튼을 같은 네이티브 helper로 연결.
  외부 system/shell/logcat/run.sh 불필요. 수집 중 앱으로 올라온 RX 프레임을 기록.
  10분 또는 약 4MiB 종료. 직전 RX 한 개 + 최신 RX 한 개. USB 마운트 공백/중첩 경로 처리.
  USB의 `ID6-DIAG-NATIVE` 최신 스냅샷만 갱신(대략 8MiB+메타데이터 상한).
  소유 marker가 다른 폴더나 symlink 파일을 덮어쓰지 않음. 기존 r14 완료 로그는 건드리지 않음.
  시작하지 않고 종료/내보내기를 해도 RX 미수집 안내와 mount/uptime snapshot을 남김.

## 검증 범위와 한계

- 기본 회귀: native helper loader/터치 깨우기, 기존 UI/grid/menu port 261 passed / 64 skipped.
- 새 r19 ARM/레이아웃 테스트 87 passed: 네 rotation table에서 6메뉴 wrap, 숨긴 메뉴 제외,
  모든 해상도의 설정 콜백, 차량 radio IDs, 화면 카드 touch/iDrive, 기존 5메뉴 경로 동일성.
- r19 + OEM resource + r18 + native helper 회귀 묶음 104 passed.
- 최종 관련 회귀 111 passed. 원본/반전 픽셀·콜백·오버레이 순서·카드 가로선 제거 검증 포함.
- 모의 SDK는 실기 SDK 동작·새 FTU 컨트롤 이벤트 전달을 보증하지 않는다.
- Ubuntu gcc native C harness의 로그 export/탭 깨우기/차량 저장/화살표 검증 성공.
  mock SDK이므로 이번 버전의 실차 성공 증거는 아니다.
- CAN 칩이 앱에 올리지 않는 조도/raw CAN은 이 logger로 받을 수 없다.
  앱 RX 및 CAN 업데이트 응답 분석용이다. 조도 전환 문제, CAN firmware 설치는 미해결.
- 블루투스 기능 경로 유지. 실기 연결 성공/재부팅 원인 해결을 PC 검증만으로 주장하지 않는다.
- 원본 PNG 크기·픽셀 정보를 보존하며 배치에 맞게 축소한다. 일부 content-preview 그림은
  실제 OEM 홈 3D Hero 장면이 아니므로 OEM HMI 전체와 동일하다고 주장하지 않는다.

## Ubuntu가 정상 부팅된 뒤

저장소 루트에서 실행한다. `paramiko`와 기존 Python dev 의존성, 로컬 r18 tree 및
PSdZData 검사 cache가 필요하다. SSH 비밀번호는 프롬프트에 입력하며 저장소에 저장하지 않는다.

```powershell
py -3.12 -m tools.build_id6_r19_vm --host 127.0.0.1 --port 2222 --user user
```

순서: Ubuntu native C harness → ARM helper (무 DT_NEEDED) → 전체 UI/ARM 생성 → 회귀 →
참조 없는 `psdz-original` cache 및 이전 생성 PNG만 패키징 사본에서 제외 → Linux mksquashfs xz/128KiB →
읽기 전용 kernel mount/전체 diff → zkfw wrap(20,689,468 byte 상한) → 최종 IMG 재추출/전체 SHA256.
실패하면 IMG를 배포하지 않는다. 원본·이전 build는 보존. 장치에 자동 flash하지 않는다.
결과는 `build/id6-r19-날짜-시각-랜덤/UI-ID6-r19.img`, SHA256/manifest/Ubuntu 로그/미리보기와 함께 저장.

실차 확인: USB 연결 → 설정 로그 시작 → 몇 초 뒤 종료/내보내기 → 폴더 확인.
화면 끄기 카드 → 한 번 탭 → 부팅 로고 없이 같은 화면/밝기 복귀 확인.
차량 선택 → 홈 복귀 → 앱/장치 재시작 후 저장 유지 확인.
