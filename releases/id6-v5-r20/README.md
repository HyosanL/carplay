# ID6 v5 r20 — 실기 검증 전 릴리즈

- 홈 카드 가로·세로 약 80%: 432×480, 카드 간격 60px 유지.
- 실제 ID6 RGB 배경 텍스처 사용. 임의 배경 가로선 제거.
- 차량 그림을 카드 위의 전용 picture control로 표시하도록 수정.
- 설정 → 차량 그림 선택: 원본 F바디 25종 + G바디 3종, 총 28종.
- 원본 source PNG 보존. 홈 차량용은 JPEG quality 98 / subsampling 0으로 인코딩해 용량 제한 준수.
- 로그/탭 깨우기는 r19 구현 유지. 실제 장치 동작은 아직 미확인, 조도 전환은 미해결.

`UI-ID6-r20.img`가 기기용 이미지. `.sha256`, `manifest.json`, `ubuntu-build.log` 포함.
`ID6-r20-previews.zip`을 풀고 gallery.html을 열면 전체 화면을 볼 수 있다.
`ID6-r20-verified-tree.zip`은 다른 PC에서 원본 PSdZData 없이 재패키징할 수 있는 파일 트리.
전체 PSdZData, VM, 비밀번호, 장치 로그는 포함하지 않는다.

소스는 `id6-v5-r20` 태그 또는 `codex/id6-r20-release-20261009` 브랜치.
`docs/HANDOFF.md`, `docs/id6-r20-release.md`부터 읽는다. main은 변경하지 않는다.
원본 추출/새 리소스 생성에는 로컬 PSdZData와 검사 cache가 필요하다.

재패키징은 실제 Linux에서 `tools/build_canbus_diag_vm.sh` 실행 후 읽기 전용 mount/full-tree diff,
`python -m zkfw wrap <sqfs> <img> --max-bytes 20689468`, 최종 재추출 및
`python -m tools.verify_release_tree <extracted-tree> <manifest.json>` 전체 SHA256 확인 순서.
`zkfw pack`만으로 배포하지 않으며 자동 flash하지 않는다.
