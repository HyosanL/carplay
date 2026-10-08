# ID6 r20 — 축소 홈 / 원본 배경 텍스처 / 28종 차량 선택

1920×720 기준 세 카드 폭 합+간격은 1,416px (r19 1,770px의 80%), 높이 480px (600px의 80%).
카드 432×480, 간격 60px 유지, x=252/744/1236, y=120. 화살표 x=180/1692.
가로·세로를 각각 80%로 해석했으며 전체 픽셀 면적은 약 64%다.

## 차량 그림 누락 수정 후보

r19는 전체 배경 underlay에 차량을 합성하고, 투명 카드 아래에 배치했다.
실기에서 차량 그림이 보이지 않는다는 사용자 보고를 받았다. 실제 SDK의 창 페인팅 순서가
원인인지 확정할 장치 캡처는 없지만, 그 의존성을 제거했다.
r20은 slide와 홈 창 이후의 실제 ZKTextView picture control(800040)에 차량을 직접 표시한다.
터치를 가로채지 않으며 홈 첫 페이지에서만 표시. 기본 F20도 helper 호출 전 리소스에 지정.
선택 시 직접 그림 경로를 교체하고 `/mnt/extsd/id6-vehicle.txt`에 저장한다.
28개 선택의 ARM callback dispatch와 C 저장/재로딩 테스트를 추가했다.
실기 정상 표시·저장 확인은 별도로 필요하다.

## 확인된 원본 차종

F06/F12/F13/F15/F16/F20/F21/F22/F23/F30/F31/F32/F33/F34/F36/F39/F40/F44/F45/F46/F48/F52/F90/F97/F98.
기존 G01/G20/G30도 유지. 총 28종. F90/F97/F98는 bmwm/id6l의 원본.
F01/F10 등은 동일 Home Hero를 이번 추출본에서 확인하지 못했으며 다른 차종으로 대체하지 않는다.
설정 → 차량 그림 선택에서 터치로 고르고 홈으로 돌아간다.
선택 화면은 모든 28종을 한 페이지에 표시한다. 기존 iDrive의 6개 배경 순환을
28종 차량 탐색으로 확장했다고 주장하지 않는다.

## 배경과 화질

원래 home surface는 코드로 그린 그라데이션/가로선이었다. 이를 제거하고 실제 ID6의
`widgetasset/background/...wi_texture2d1_bitmap.png`를 홈 배경,
`...wi_texture2d2_bitmap.png`를 카드 바탕으로 사용한다. RGB 원본 픽셀을 배치 크기에 리샘플링한다.
다른 tex_line/glow/sky RGB 채널 마스크를 임의 색상 그림으로 붙이지 않는다.
이는 실제 원본 배경 텍스처 사용이지 BMW 셰이더/3D 렌더러 전체 이식은 아니다.

차량 source PNG/해시를 보존한다. 모든 차종을 파티션 상한 안에 넣기 위해 홈 차량 표시용은
원본 해상도를 낮추지 않고 카드 배경 위에 합성한 JPEG quality 98, chroma subsampling 0으로 인코딩.
따라서 표시용 파일은 원본 PNG와 바이트/픽셀이 동일한 무손실 복제본이 아니다.
미사용 source Hero PNG 중복만 IMG에서 제외하며 동적 card-MODEL.jpg와 선택 썸네일은 유지.

## 검증 / 배포

관련 Python/ARM 테스트 168 passed. Ubuntu native C harness 성공.
Linux xz/128KiB mksquashfs, read-only kernel mount/full-tree diff 및 최종 IMG hash 비교를
통과한 경우에만 배포한다. 설치 파일/해시는 `releases/id6-v5-r20/verification.json` 참조.
빌더/패키저 이름은 호환성을 위해 `tools/build_id6_r19_vm.py`, `tools/package_id6_r19_release.py` 유지.
출력은 r20이며 원본 PSdZData 로컬 cache 또는 verified-tree ZIP으로 계속 작업한다.
로그·깨우기 동작은 r19 네이티브 구현 유지. 실차 성공과 조도 즉시 전환은 미확인/미해결.
