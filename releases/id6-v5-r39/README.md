# ID6 r39 — 바로가기 상태와 독립 조그 선택

홈 연결 바로가기는 기본회색, 누름/별도 조그선택 시 빨간색입니다.
조그 순서: 내 차량 → 내비게이션 → 연결 바로가기 → 커뮤니케이션 → 미디어 → 설정 → 화면 끄기.
미연결이면 추가 선택은 없습니다. 내비 카드 자체는 기존 하위메뉴를 엽니다.
뒤로 카드는 작은 홈 그림 대신 실제 ID6의 주황 controller arrow를 좌향으로 조합했습니다.

## 설치 파일

`UI-ID6-r39.img` — 20,439,612bytes, 제한20,689,468bytes보다249,856bytes 작음.

SHA256: `56ff7894725423d1be3609a3ad7d154c042c99dbd954ea8973aa5859eff62dd8`

Linux mksquashfs xz128KiB, read-only kernel mount/full-tree diff, wrap 후2,153개 파일 해시 검증 통과.
추가260개 ARM/UI 및27개 CAN catalog 시험, 기존273개 CAN센서/18개 속도/120개 관련/99개 ABI/379개 빌드 시험 통과.
Ubuntu 원래 native 진단/깨우기 harness와 확장 홈 조그/상태 harness 통과.
실제 SDK 표시/조그/Android Auto 동작은 설치 후 확인이 필요합니다. 자동 플래시는 하지 않습니다.

`libiap.so`와 다른 통신 라이브러리는 r38과 바이트 동일합니다. 바뀐 기존 파일은
홈 FTU464종, 뒤로 PNG2개, libzkgui/native helper2개뿐입니다. 나머지1,680개는 그대로입니다.
화면 끄기/밝기/로깅 정책, Bluetooth 기능, MCU/CAN 펌웨어를 변경하지 않았습니다.
CAN0%와 독립 조도 전환은 해결되지 않았습니다.

## 제공 파일

- IMG / SHA256 / manifest / verification: 설치 후보와 전체 검증.
- ID6-r39-previews.zip / r39-overview.jpg: 실제 리소스 정적 렌더, 연결·선택은 명시적 예시.
- ID6-r39-verified-tree.zip: 다른 PC에서 필요한 포장 트리 복원용.
- can-signal-catalog.json: 보관 CAN34개 처리 ID 및 handler 주소. 설치 CAN44 덤프는 아님.
- ubuntu-build.log: 전체 Linux 빌드 출력. 원시 차량 로그/인증정보는 포함하지 않음.

## 기기 시험

정차 상태에서 연결 → 홈의 회색 바로가기 → 터치 누름 빨간색 → 조그로 내비/바로가기/커뮤니케이션을 각각 선택.
바로가기에서만 누르면 연결된 투사 화면으로 복귀하고, 내비 제목에서는 기존 하위메뉴가 떠야 합니다.
연결 해제 시 바로가기와 추가 조그 정차점이 없어야 합니다. 역방향과 페이지 왕복도 확인하세요.
회귀가 있으면 시험을 멈추고 이전 정상 IMG로 복귀하세요.

소스 설명: `docs/id6-r39-shortcuts.md`, `docs/can-signal-catalog-2026-10-20.md`.
다른 PC에서는 `docs/HANDOFF.md`를 먼저 읽고 릴리스 검증/트리를 복원하세요.
