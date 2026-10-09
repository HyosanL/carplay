# ID6 v5 r23 — F20 런타임 색상 합성 시험판

설정 → 차량 아이콘 선택 → F20 → 색상 선택.
원본과 BMW 대표 색상 9종. 앱이 기존 그림의 차체를 직접 합성한다.
색상별 차량 이미지는 IMG에 넣지 않는다. 색상은 화면용 근사 표현이다.
선택 저장 후 다음 앱 시작/재부팅 시 적용. 다른 27차종은 원본 색상 유지.

r22 차량 변경 성공은 사용자가 확인했다. r23 색상 표시/저장 실기 시험은 아직 미확인.
로깅 개발 중단. 화면 끄기/조도 전환 수정판이 아니다.

- `UI-ID6-r23.img`: 설치 이미지. 자동 설치하지 않는다.
- `.sha256`, `manifest.json`, `ubuntu-build.log`: 빌드/전체 파일 검증 근거.
- `ID6-r23-previews.zip`: gallery.html, 전체 화면과 실제 C 합성 결과.
- `ID6-r23-verified-tree.zip`: 원본 cache 없이 재패키징 가능한 검증 트리.

소스 `codex/id6-r23-release-20261009` / `id6-v5-r23`.
`docs/HANDOFF.md`, `docs/id6-r23-runtime-color.md`부터 읽는다.
Ubuntu Linux mksquashfs → 읽기 전용 kernel full-tree diff → max 20689468 wrap →
재추출 전체 hash 검증 필수. main 변경 없음.
검증 크기/해시/테스트 결과는 `verification.json` 및 첨부 manifest를 따른다.
