# ID6 v5 r21 — 실기 검증 전 릴리즈

- 홈 카드 495×570: r19 대비 가로 -10%, 세로 -5%, 카드 간격 60px 유지.
- 좌우 화살표는 카드와 화면 가장자리 사이 여백 중앙.
- 차량 그림을 카드 이미지에 통합해 홈 넘김 때 독립적으로 떠 있던 overlay 제거.
- 설정 → 시스템 정보: OTA/공장 초기화와 같은 버튼 모양으로 차량 아이콘 선택,
  진단 로그 시작, 로그 종료/내보내기 통합. 별도 상단 버튼 제거.
- 28차종 원본 차량 그림. 선택 저장 후 다음 앱 시작 시 홈에 적용.
- OEM 배경 유지, 차량 카드/선택 썸네일 JPEG quality 94 / chroma subsampling 0. 원본 PNG는 audit cache 보존.
- 로그/탭 깨우기는 r19 구현 유지. 실제 장치 성공 미확인, 조도 전환 미해결.

`UI-ID6-r21.img`가 기기용 이미지. `.sha256`, `manifest.json`, `ubuntu-build.log` 포함.
`ID6-r21-previews.zip`의 gallery.html에서 전체 화면을 확인한다.
`ID6-r21-verified-tree.zip`은 다른 PC에서 원본 PSdZData 없이 재패키징 가능한 트리다.
전체 PSdZData, VM, 비밀번호, 장치 로그는 포함하지 않는다.

소스: `id6-v5-r21` 태그 또는 `codex/id6-r21-release-20261009` 브랜치.
`docs/HANDOFF.md`, `docs/id6-r21-release.md`부터 읽는다. main은 변경하지 않는다.
실제 Linux 빌드/읽기 전용 kernel mount/full-tree diff, max-bytes 20689468 wrap,
최종 재추출 전체 hash 검증이 필수. 자동 flash하지 않는다.

완료 결과: IMG 20,533,820 bytes, 한도까지 155,648 bytes 여유.
재추출 전체 2,145파일 hash 일치, 관련 pytest 167 passed, native C harness 성공.
