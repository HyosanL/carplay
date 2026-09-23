# 승인 시안 반영 — ID6 F20 LCI v2

## 이번 빌드

이전 단순 카드 테마 대신, 사용자가 승인한 **F20 1시리즈 후기형 실루엣 시안**을
실제 앱 리소스와 FTU 레이아웃에 반영했다. 생성한 시안 전체를 배경으로 붙인 것이 아니다.
차량·도시·지구본·계기판 등의 그림은 이미지 리소스이고, 제목·포커스·슬라이더·체크박스·
설정 목록은 기존 앱의 네이티브 컨트롤이다.

- 베이스: `T113-01-02-20260910-01` OTA 앱. 원본 SHA256은 manifest.json에 기록.
- 메인: 1920×720, 4열·2페이지. 8개 기능과 순서 유지.
- My BMW: F20 LCI 5도어, 어두운 차체와 은색 윤곽.
- 분리된 제목 띠·왼쪽 정렬·붉은 그라데이션·청색이 아닌 차콜 배경.
- 내비게이션, 연결, 미디어 하위 타일과 설정 6개 분류, 블루투스, 음악, 동영상, EQ,
  공장설정, 배경 선택 등의 공통 UI 적용.
- 설정의 **후진 설정**은 원래 기능이므로 시안의 5개 목록에 맞추려고 제거하지 않았다.
- 실제 후방카메라 영상, 주차 가이드, 경고색, 계기판 실시간 게이지는 보존.
- CarPlay/Android Auto/차량 원래 화면 자체는 외부에서 들어오는 영상이므로 수정하지 않음.

승인 시안과 실제 앱 사이의 조정:

- 실제 기존 상태표시줄/버튼 ID/메뉴 명칭을 유지한다. 가짜 시각·연결 상태·페이지 점은 넣지 않는다.
- 타일 제목은 네이티브 텍스트이며, 본문 설명은 정적 영어 리소스이다.
- 터치 누름 상태는 진한 빨간 제목 띠, iDrive 포커스는 기존 오버레이 구조에 맞춘
  반투명 빨간 띠와 밝은 테두리이다. 오버레이가 글자를 덮어 지우지 않도록 처리했다.
- 설치 후 앱의 번역/폰트/저장한 테마 모드와 동적 상태에 따라 정적 렌더와 차이가 생길 수 있다.
- 10.25인치라는 대각선 크기만으로 해상도를 보장하지 않는다. 기존 프로젝트의 1920×720
  community 메인 모드가 대상이며, 다른 모드에서 4열 배치를 보장하지 않는다.

## 미리보기

`01-home-page1.png`부터 `20-home-idrive-focus.png`까지 **20장**을 추출했다.
`preview-highlights.jpg`는 주요 화면 6장, `overview.jpg`는 전체 화면 모음이다.

이는 최종 패키지의 PNG/FTU를 정적으로 렌더링한 것이며 **실기 스크린샷이 아니다**.
설정 왼쪽 목록의 텍스트/선택 항목은 네이티브 목록 템플릿에 넣은 명시적 미리보기 데이터다.
언어 목록·파일 목록·Wi-Fi 검색·시간·버전 등은 실제 실행 시 채워지므로 일부 영역이 비어 있다.
보이는 밝기 숫자나 슬라이더 위치도 실측값이 아니다. 앱 버전은 FTU의 오래된 설계용 문자열
대신 `[runtime app version]`으로 표기한다.

## 화면 끄기 / CAN 업데이트 진단

이전 OTA 진단판의 라이브러리를 그대로 재현 사용한다. 이 UI 작업에서 CAN 펌웨어를
변경하거나 CAN 업데이트를 강제하지 않았다.

1. 주차 상태에서 현재 앱/MCU/CAN 버전과 설정을 기록하고, 원본 OTA 및 복구 절차를 준비한다.
2. `.img`는 **앱 업데이트용**이다. CAN/MCU 업데이트 항목에 넣지 않는다.
3. 홈 화면 좌상단 x<160, y<100을 약 0.7초 이상 누르는 화면 끄기 패치가 포함되어 있다.
4. 공장 비밀번호 입력에서 `2580 → OK`로 로그 수집을 시작한다.
5. CAN 업데이트 증상 및 화면 끄기/복귀를 확인한 뒤 `2582 → OK`, 약 30초 대기한다.
6. USB의 `t113.log`, `so.log`, `t113_diag.txt`를 가져온다.

```powershell
py -3.12 -m mods.canbus_diagnostics log E:\t113.log
```

2582는 USB의 `run.sh`를 root로 실행할 수 있으므로 수집용 USB에 불필요한 스크립트를 두지 않는다.
앱 내부 로그 뷰어는 없으며 USB 추출 방식이다. 진단 로깅은 장기 상시 사용용이 아니다.
**조도 전환·CAN 0%·실제 패널 꺼짐이 해결됐다는 뜻은 아니다. 실기 검증과 로그 확인이 필요하다.**
자동 설치나 차량 플래시는 실행하지 않았다. USB 복구를 무조건 보장하지 않는다.

## 재현

기존 출력 경로를 덮어쓰지 않는다. 새 경로를 사용한다.

```powershell
py -3.12 -m mods.id6_approved C:\Shared\id6-approved-new build\id6-preview-new
```

Linux VM:

```bash
sudo bash ~/Shared/build_canbus_diag_vm.sh ~/Shared/id6-approved-new ~/Shared/id6-approved-new.sqfs
```

```powershell
py -3.12 -m zkfw wrap C:\Shared\id6-approved-new.sqfs build\UI-ID6-approved-new.img
py -3.12 -m zkfw unpack build\UI-ID6-approved-new.img build\id6-verify-new
py -3.12 -m pytest -q -m "not slow"
```

내장 imagegen으로 보조 그래픽 및 텍스트 제거본을 제작했다. 원본과 최종 프롬프트는
`assets/id6-approved/` 및 `assets/id6-approved/PROMPTS.md`에 보존했고 manifest.json에 해시를 기록한다.
미리보기 생성기는 `sim/id6_approved_render.py`, 테마 생성기는 `mods/id6_approved.py`이다.

## 검증 결과 및 최종 파일

- 전체 회귀 테스트: **195 passed, 2 skipped, 10 deselected** (`-m "not slow"`).
  이후 최종 그래픽 정리 후 테마 테스트 24개를 재실행하여 모두 통과했다.
  skip 2건은 Windows PATH에 bash/sh가 없는 기존 USB runner 테스트이다.
- 96개 변경 레이아웃을 포함해 모든 FTU의 기능 ID·메뉴 순서·가시성·동작 필드 보존 검증.
- 메인 터치 타일과 iDrive 포커스 위치 일치, 6개 설정 항목 유지, 슬라이더 범위 보존 테스트.
- Linux 실제 mksquashfs 생성 및 read-only kernel mount 전체 diff 통과.
- 최종 `.img` 재추출 **1100개 파일** SHA256 전체 일치, 불필요한 추가 파일 없음.
- OTA + community 메뉴 + screen-off diag + RX 로깅 라이브러리 재현 일치.
- VM은 작업 전과 같은 poweroff 상태로 복구.
- 파일: `UI-OTA-ID6-F20-LCI-APPROVED-v2.img`, **23,831,100 bytes**.
- SHA256: `abde3c4a7b88e51df51885f8ac5bfe600924c9f093158f7b11234d813bf86ee6`.

소프트웨어 및 패키징 검증이며, 실기 설치·터치·iDrive·후방카메라·패널 전원 검증을 대신하지 않는다.
