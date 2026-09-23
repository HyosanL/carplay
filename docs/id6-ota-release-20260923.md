# OTA ID6 F20 진단 빌드 — 2026-09-23

## 베이스와 변경 범위

- 원본: `references/firmwares/update2607latestOTA.img`
- 실제 앱 버전: **T113-01-02-20260910-01**. OTA XML/다운로드 파일명의 `20260309`와 다르다.
- 원본 SHA256: `3d2b8cb5b3649b586a460d2a0d9bfb2cd17b86e0d069c17291bf506a9ed786f3`.
- 2026-09-23 OTA 서버의 일반 `.img` ETag/MD5 `7d683525ab7675616d6056f6ca573664`가 보관본과 일치함을 확인했다.
- 메뉴 연결은 community 패치를 최신 OTA 주소에 맞춰 적용했다. 2603의 라이브러리를 복사하지 않는다.
- 메인: **1920×720, 4열, 2페이지**, 기존 8개 메뉴와 터치/iDrive ID·순서 유지.
- F20 차량 이미지를 유지하며 회색 제목 띠, 청회색 배경, 빨간 선택 표시로 재구성했다.
- 내비게이션/연결/미디어 하위 메뉴, 설정/시스템/공장설정/블루투스/음악/동영상/EQ/배경/연결 도움말 등의 공통 UI도 같은 스타일을 적용했다.
- 하위 페이지의 기능 배치, 입력 필드, 목록과 버튼 연결은 유지한다. 모든 아이콘을 BMW 순정 아이콘으로 대체한 것은 아니며 **ID6 스타일을 적용한 기존 앱**이다.
- CarPlay/Android Auto 및 차량 원래 화면의 영상 내용은 바꾸지 않는다.
- 후방카메라 가이드·주차 센서·도어/차량 경고·계기판 게이지와 의미 있는 경고색은 보존한다.

10.25인치는 대각선 크기이므로 그 자체가 해상도를 뜻하지 않는다. 이 빌드의 메인 배치는
기존 프로젝트가 대상으로 삼은 **1920×720 / community 메인 모드**를 유지한다.
다른 UI 모드/해상도로 설정된 실제 장치에서는 먼저 현재 설정을 확인한다.

## 포함된 진단 기능

1. 홈 화면 좌상단 **x < 160, y < 100**을 약 **0.7초 이상 길게 누르기**:
   화면 끄기 패치. `resetUserTimer`가 아닌 `registerUserTimer`를 사용한다.
   설정 화면의 홈 버튼을 길게 누르는 동작은 대상이 아니다.
2. 공장 비밀번호 입력란 **2580 → OK**: 로그 수집 시작.
3. 기존 CAN 업데이트 0% 증상과 화면 끄기/깨우기를 재현.
4. **2582 → OK**, 약 30초 대기: USB로 `t113.log`, `so.log`, `t113_diag.txt` 내보내기.
5. PC 분석:

```powershell
py -3.12 -m mods.canbus_diagnostics log E:\t113.log
```

CAN/시리얼의 기존 네이티브 수신 로그를 활성화했으므로 무음 거절 상태값과 응답 여부를 조사할 수 있다.
**앱 안에 새 로그 뷰어를 추가한 것은 아니다. USB 내보내기와 PC 분석 방식이다.**
2582는 USB에 `run.sh`가 있으면 root 권한으로 실행하는 기존 진단 기능도 포함하므로,
수집 전용 USB에 의도하지 않은 `run.sh`를 두지 않는다.

## 설치 전 주의

- 이것은 **앱 업데이트용 `.img`**이며 CAN 펌웨어 `.mce`가 아니다. CAN/MCU 업데이트 항목에 넣지 않는다.
- 차량 주차 상태에서 안정적인 전원을 확보하고, 현재 앱/MCU/CAN 버전과 설정을 기록한다.
- 복구에 사용할 원본 OTA 파일을 별도 USB/PC에 보관한다. 이 패키지는 자동 설치/차량 플래시를 실행하지 않았다.
- 실제 장치의 기존 앱 업데이트 절차로 설치해야 한다. 앱 설치 성공·화면/터치/iDrive·후진 화면을 먼저 확인한다.
- 원래 선택한 배경이 남아 있으면 Style에서 첫 번째 배경을 선택한다.
- 이 빌드는 진단용이다. 시리얼 로그량과 수집 비용이 증가하므로 장기 상시 사용을 권장하지 않는다.
- **조도 기반 즉시 전환과 CAN 0% 문제를 해결했다고 판단할 수 없다.** 실제 응답 로그가 필요하다.
- 화면 끄기/복귀도 코드·에뮬레이터 수준 검증이며, 물리 패널 동작은 차량에서 확인해야 한다.

## 이미지와 검증

`01-home.png`부터 `12-factory.png`, `overview.jpg`는 **패키지의 실제 PNG/FTU로 만든 정적 렌더**다.
차량 촬영 이미지나 실제 앱 실행 스크린샷은 아니다. 동적 목록, 미디어 제목, 연결 상태,
시간, 선택 상태 및 폰트는 닫힌 소스 런타임에서 채워져 차이가 날 수 있다.
설정 왼쪽 동적 목록을 임의 값으로 채우지 않았으며, 앱 버전의 오래된 FTU 설계용 문자열은
미리보기에서 `[runtime app version]`으로 표시했다. 설치 앱 버전은 위 OTA 버전이다.

`manifest.json`에 원본 해시, 변경 파일, 전체 1035개 파일의 SHA256을 기록한다.
실제 `mksquashfs`로 생성하고 Linux 커널에 읽기 전용 마운트한 뒤 원본 트리 전체와 비교했다.
`.img`의 MD5 seal/CRC를 재생성하고 최종 이미지 재추출 파일도 전체 비교한다.

이번 산출물 검증 결과:

- 테스트 **171 passed, 2 skipped, 10 deselected** (`-m "not slow"`).
  skip 2건은 Windows에 bash/sh가 없어 실행하지 않은 기존 USB runner 셸 테스트다.
- 테마 전후 모든 FTU의 기능 ID·위치·순서·가시성·동작 필드 보존 테스트 통과.
- `KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK` 및 최종 이미지 재추출 1035개 SHA256 일치.
- 패키지의 라이브러리가 OTA 원본 + community 메뉴 + 수정된 screen-off/diag + RX 로깅의
  재현 빌드와 바이트 단위로 일치.
- `.img`: **17,527,356 bytes**.
- SHA256: `6ef1434eb2a3277a9ec5e539a0a5fd4e2282196c2c76c0996b7c104cd5742910`.
- 빌드 VM은 검증 후 종료하여 원래 poweroff 상태로 복구했다.

## 재현 빌드

기존 경로를 덮어쓰지 않으므로 새 출력 디렉터리를 지정한다.

```powershell
py -3.12 -m mods.id6_theme C:\Shared\ota-id6-diag-new build\id6-preview-new
```

Linux VM에서:

```bash
sudo bash ~/Shared/build_canbus_diag_vm.sh ~/Shared/ota-id6-diag-new ~/Shared/ota-id6-diag-new.sqfs
```

PC에서:

```powershell
py -3.12 -m zkfw wrap C:\Shared\ota-id6-diag-new.sqfs build\UI-OTA-ID6-new.img
py -3.12 -m zkfw unpack build\UI-OTA-ID6-new.img build\id6-verify-new
py -3.12 -m pytest -q -m "not slow"
```

미리보기만 다시 추출:

```powershell
py -3.12 -m sim.id6_render C:\Shared\ota-id6-diag-new build\id6-preview-new
```
