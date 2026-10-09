# ID6 v5 r28 — CAN/주야간 진단 확대

설정의 ‘진단 로그 시작’ → CAN 업데이트 또는 라이트 전환 재현 →
‘수집 종료 / USB 내보내기’를 사용한다. 2580 입력을 요구하지 않는다.
USB의 ID6-DIAG-NATIVE에는 RX뿐 아니라 id6-events.log, coverage.txt와
가능한 백라이트 상태 파일도 포함한다.

송신 요청/원시 수신, UART write 결과, 파일 검사 분기/원본 헤더/길이/체크섬,
업데이트 timer/상태, 밝기·야간모드 요청/SDK 값 변화를 추가 계측했다.
최대10분, RX/events 각4MiB, 현재/직전 세션 하나씩. 무한 누적하지 않는다.

밝기 슬라이더60은 앱 내부에서40을 더해 이미 SDK100을 요청한다.
100 초과가 지원된다는 근거가 없어 상한은 유지했다. 최저값 보정은 유지한다.
28차종 ID6 원본/저장·재부팅/홈3+3 유지. 색상 합성 없음.

- UI-ID6-r28.img: 설치용 이미지. 자동 flash 없음.
- .sha256 / manifest.json / ubuntu-build.log: 검증 근거.
- ID6-r28-previews.zip: 전체 화면 정적 미리보기.
- ID6-r28-verified-tree.zip: PSdZData 없이 재패키징할 수 있는 검증 트리.

Linux mksquashfs → read-only kernel/full-tree diff → wrap → 전체 파일 해시 확인.
수치는 verification.json 및 manifest 참조. 새 계측의 실기 수집 확인은 별도다.
CAN 업데이트0%와 조도 기반 즉시 전환을 해결했다고 주장하지 않는다.
CAN 칩에서 걸러진 차량 원시 신호는 앱 로그로 받을 수 없다.
raw 사용자 로그/개인정보는 포함하지 않는다.

소스: codex/id6-r28-release-20261009 / id6-v5-r28. main 변경 없음.
docs/HANDOFF.md와 docs/id6-r28-diagnostics-and-brightness.md에서 재개한다.
