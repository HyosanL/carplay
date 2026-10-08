# ID6 원본 리소스 재구성 / 홈 3열 — 2026-10-09

사용자는 ID7 전환을 취소하고 ID6 리소스를 최대한 사용하는 앱 재구성을 승인했다.
홈은 메뉴 3개씩, 8개 기존 메뉴를 3+3+2로 배치한다. ID·메뉴 순서·기능 경로를 유지한다.

- 후보 트리: `build/id6-r18-three-tree`
- 전체 정적 미리보기: `build/id6-r18-three/gallery.html`
- 출처/원본 해시/생성본/남긴 제어 그림/파일 해시: 같은 폴더 `manifest.json`
- 설치용 IMG는 아직 없다. 이전 후보·원본·실차 기록을 보존했다.

## 변경

134 FTU를 처리하는 ID6 공통 스킨과 OEM PNG 기반 홈/하위 메뉴를 적용했다.
F20 Hero, ID6 지도 content-preview, 전화·CarPlay·Bluetooth·설정·동영상 등의
원본 그림, 차량/전화/미디어/설정 기호·홈 버튼·체크박스·슬라이더·재생 기호를 사용한다.
차량 제목 기호를 설정 기어 대신 OEM 차량 기호로 바로잡았다.
Android Auto·AirPlay 그림 두 개만 앞서 제작한 생성본이며 manifest에 구분한다.

홈 3페이지에 맞춰 native iDrive 선택 어댑터도 수정했다. 초기 페이지에서 목표
페이지까지 필요한 이전/다음 호출을 수행한 후 기존 radio ID를 선택한다.
다른 바이너리·native helper는 그대로 유지한다. 실제 iDrive 페이지 전환은
장치 SDK에서 다시 확인해야 한다.

설정·Bluetooth·미디어·팝업 외형은 수정하지만 기존 데이터·상태·터치 구조를 유지한다.
홈 geometry/cols/iconSize/hover 배치만 허용된 의미 구조 변경이며 테스트로 분리한다.
카메라·공조·차량 상태의 투명 오버레이 및 스포츠 속도/RPM 연결을 가리지 않는다.

## 아직 동일하지 않은 부분

- 내비 그림은 실제 ID6 content-preview 원본이지 사진 속 3D 홈 skyline은 아니다.
- 배경·프레임·선택 그라데이션은 앱 엔진에 맞춘 코드 조합이며 OEM 셰이더 실행은 아니다.
- 일치하는 원본을 못 찾은 제어/상태 그림은 기능 안전을 위해 남겼다.
- 정적 렌더로 모션·효과·실기 글꼴·터치·Bluetooth 연결을 검증하지 않았다.
- 로그·깨우기 실패와 조도 기반 전환은 미해결. 이번 변경으로 해결됐다고 주장하지 않는다.
- Linux 패키징 및 최종 20,689,468 bytes 제한 검증 전에는 설치를 권하지 않는다.

## 재현

```powershell
py -3.12 -m tools.prepare_id6_r17_port build/id6-r16-review-final-tree build/NEW-tree build/NEW-preview build/nbt-id6-original-inspection --generated assets/id6-r17-generated --cols 3
py -3.12 -m pytest -q tests/test_id6_v4.py tests/test_id6_psdz_port.py tests/test_id6_three_home.py tests/test_native_id6_patch.py tests/test_id6_rejected_candidate.py
```
