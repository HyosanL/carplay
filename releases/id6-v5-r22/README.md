# ID6 v5 r22 — 차량 선택 수정, 실기 검증 전

- 차량 선택값을 내부 `/data`에 저장하고 rename 메타데이터까지 동기화.
- 기본 홈뿐 아니라 15개 해상도별 홈 Activity에도 차종 선택 적용.
- 설치 후 차종을 다시 선택하고 저장 완료를 확인한 뒤 재부팅해 적용 여부 확인.
- 28차종 원본 기본색 유지(F20은 회색). 파티션 용량/복잡도를 고려해 색상 선택은 추가하지 않음.
- 홈 디자인/화살표/기존 앱 기능 및 screen-off 구현 유지.
- 로깅 개발은 사용자 요청으로 중단. 기존 구현 보존, 실기 성공을 주장하지 않음.
- 조도 기반 즉시 전환은 미해결. 차량 선택도 실기 재검증이 필요함.

`UI-ID6-r22.img`가 설치용. `.sha256`, `manifest.json`, `ubuntu-build.log` 포함.
`ID6-r22-previews.zip`의 gallery.html에서 전체 화면 확인.
`ID6-r22-verified-tree.zip`은 PSdZData 없는 다른 PC에서도 재패키징 가능한 파일 트리.
새 원본 UI/차량 리소스 재생성에는 로컬 PSdZData 검사 cache가 필요함.

소스: `id6-v5-r22` 태그 또는 `codex/id6-r22-release-20261009` 브랜치.
`docs/HANDOFF.md`, `docs/id6-r22-release.md`부터 읽는다. main은 변경하지 않음.
실제 Linux mksquashfs → 읽기 전용 kernel mount/full-tree diff → max-bytes 20689468 wrap →
최종 재추출 전체 hash 검증 필수. 자동 flash 금지.

검증 완료: IMG 20,533,820 bytes, 여유 155,648 bytes. 최종 2,145파일 hash 일치,
관련 pytest 195 passed, Ubuntu native C harness 성공. 실제 기기 재시험 필요.
