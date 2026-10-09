# ID6 v5 r27 — 차량 선택 저장 및 재부팅

설정 → 차량 아이콘 선택 화면 아래의 **저장 및 재부팅** 버튼을 누르면
현재 차종을 저장·동기화하고 순정과 같은 비강제 reboot를 요청한다.
저장 실패 시 재부팅하지 않는다. 28차종 선택 및 ID6 원본 그림 유지, 색상 합성 없음.

첫 실제 USB RX export 수령. 약24초, 정상60프레임 확인.
이번 기록에는 CAN 업데이트 승인/거절 ACK 및 주야간 전환 메시지가 없으며
0% 원인이나 라이트/밝기 전환 사건은 확인되지 않았다. 자세한 내용은
docs/id6-r27-save-reboot-and-log-review.md 참조. raw logs는 릴리즈에 포함하지 않는다.
PC 로그 분석기 checksum 대응 수정. 기기 로깅/밝기/화면 끄기/CAN firmware 변경 없음.

- UI-ID6-r27.img: 설치용. 자동 flash 하지 않는다.
- .sha256 / manifest.json / ubuntu-build.log: 최종 파일 검증 근거.
- ID6-r27-previews.zip: 전체 화면 gallery 및 차량 선택/재부팅 미리보기.
- ID6-r27-verified-tree.zip: PSdZData 없이 재패키징 가능한 검증 트리.

Linux mksquashfs → read-only kernel/full-tree diff → wrap → 전체 hash 검증.
검증 수치는 verification.json 및 manifest 확인. 재부팅 버튼은 실기 확인 별도.
소스: codex/id6-r27-release-20261009 / id6-v5-r27. main 변경 없음.
docs/HANDOFF.md와 docs/id6-r27-save-reboot-and-log-review.md부터 읽는다.
