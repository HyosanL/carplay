# PSdZData 원본 기반 UI 포팅 r17 — 2026-10-09

## 상태

전체 앱 스킨의 **검토 후보**다. BMW HMI 실행 엔진 전체 이식이나 모든 장면의
픽셀 동일성은 달성하지 않았다. 설치용 IMG도 아니다.

사용자 요청은 그림만이 아니라 모든 UI를 ID6 기준으로 바꾸되 기존 앱 기능을
유지하는 것이다. 없는 그림만 ID6풍 생성으로 보충하도록 추가 승인을 받았다.
r16의 커뮤니티 홈 그림 복귀는 여전히 거절된 이력이고 생성기를 재활성화하지 않는다.

- 후보 트리: `build/id6-r17-psdz-port-final-tree`
- 화면별 미리보기: `build/id6-r17-psdz-port-final/gallery.html`
- 생성/출처/전체 파일 해시: 같은 폴더의 `manifest.json`
- 원본: 사용자 Full 4.60.42의 SWFL 2719/2720, 버전 007_051_002

## 적용 범위

모든 134개 FTU(해상도 변형 포함)를 순회하여 공통 스킨을 적용한다.
홈 4+4, 연결/내비게이션/미디어 카드, 설정, 블루투스 설정·전화·연락처·통화기록,
플레이어, 시스템 설정, 실제 팝업의 배경·제목·선택 행을 정리했다.
홈 그림 16종은 원본 PNG 또는 명시된 생성본으로 교체했고 커뮤니티/과거 생성
atlas 그림을 다시 쓰지 않는다. 홈/체크박스/슬라이더 커서/미디어 재생 기호와
일부 설정 기호에 OEM PNG를 적용했다. 버튼의 눌림 상태는 공통 빨간 행으로 조합한다.

카메라/차량 상태/공조/스마트폰 투사 오버레이의 투명 영역과 원래 데이터 표시는
불투명 배경으로 가리지 않는다. 스포츠 속도/RPM 바늘과 수신 연결도 보존했다.
숨겨진 버튼을 임의로 되살리거나 새로운 라우트/차량 데이터를 만들어내지 않는다.

## 원본과 새 제작을 구분

- F20 차량: `bmw/id6l/.../hero_myvehicle_F20/id6hero_f20.png` (378×243).
- 내비게이션: `bmw/id6l/.../navi/cp_nav_3d_buildings/cp_nav_3d_buildings.png`.
  실제 ID6 content-preview 지도 그림이다. 사진 속 **빌딩형 홈 3D 장면은 아직
  해독하지 못했다**. 이 둘을 같은 원본 그림이라고 주장하지 않는다.
- CarPlay/블루투스/전화/동영상/설정 등의 그림은 로컬 OEM PNG.
- Android Auto와 AirPlay 두 그림만 `assets/id6-r17-generated/`의 신규 생성본.
  원본 없음, 생성본임을 manifest에 별도로 명시한다.
- 배경·카드 프레임·선택 행은 FlyThings 화면 규격에 맞춘 코드 기반 조합이다.
  OEM의 RGB 셰이더 마스크를 완성된 배경인 것처럼 붙이지 않았다.
- 일치하는 OEM 리소스를 못 찾은 상태/제어 아이콘은 기능 보존을 위해 유지한다.
  목록은 manifest `retained_control_resources`. **전체 원본 UI 교체 완료는 아님**.

원본 소속은 추출 보고서의 가까운 헤더 추정만 믿지 않는다. BIN 내 바로 앞 FIL
헤더·파일 인덱스·PNG 길이·마커 및 PNG 바이트/SHA256/Pillow 검증을 통과해야 사용한다.
원본 PNG는 후보의 `ui/id6/psdz-original/`에 바이트 그대로 별도 보관한다.
큰 원본을 잘라 키우거나 palette 양자화하지 않고, 종횡비와 alpha를 유지해 축소만 한다.

## 기능 검증 범위

각 FTU의 표시 속성만 제외한 전체 구조를 변경 전후 재귀 비교한다. ID·caption·text/
번역 키·visible·touchable·checked·좌표·목록·범위·값 등의 불일치면 중단한다.
모든 비-UI 파일과 lib 바이너리는 r16 원본 후보와 그대로 일치해야 한다.
이 검사는 **실기 Bluetooth 연결, 터치, iDrive, 카메라, 로그, 깨우기 성공 보증이 아니다**.

2580/2582 USB 폴더 미생성, screen-off 뒤 부팅 로고로 재시작한 실차 이력은 유효하다.
이번 UI 포팅은 네이티브 수정 후보를 보존했을 뿐 새로운 하드웨어 해결을 주장하지 않는다.
조도 기반 즉시 주야간 전환도 미해결이다.

## 재현

```powershell
py -3.12 -m tools.prepare_id6_r17_port build/id6-r16-review-final-tree build/NEW-tree build/NEW-preview build/nbt-id6-original-inspection --generated assets/id6-r17-generated
py -3.12 -m pytest -q tests/test_id6_psdz_port.py tests/test_inspect_nbt_swe.py tests/test_id6_rejected_candidate.py tests/test_id6_r15_home.py
```

OEM 캐시는 ignored build에 남긴다. 원본 재배포 권한은 확인하지 않았고 GitHub로
자동 업로드하지 않는다. 로컬 스크립트/생성본만으로 다른 PC에 OEM 자료가 생기지 않는다.
새 IMG에는 Linux mksquashfs→read-only 커널/full-tree 비교→wrap→재추출 검증과
20,689,468 bytes 제한을 별도로 적용해야 한다.
