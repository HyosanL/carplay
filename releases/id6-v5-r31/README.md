# ID6 v5 r31 — CarPlay 위치 요청 계측

CAN0%/조도 즉시전환/차량 위치·방위 전달/아이폰 발열 개선은 아직 미해결이다.
기존 UI/차량선택/밝기/화면끄기를 유지하고 libiap 위치 요청·콜백 분기에 수동관찰만 추가했다.
원래 protocol/callback/위치 feed는 변경하지 않는다. MCU/CAN firmware 교체 없음.

정차 상태에서 설정 진단 시작 → CarPlay 연결 → 내비 실행 → 정상 사용 →
정차 후 진단 종료/USB내보내기. 주행 중 기기 조작 금지.2580 입력 필요 없음.
기존 CAN summary/raw logs와 새 iap2-location.bin/status.txt를 함께 보내면 된다.
새 계측은 요청ID/mask/rate만,좌표/인증bytes 없음. 기존 APP로그는 식별정보가 있을 수 있다.
600초,기존RX/events 각각4MiB,위치metadata1024records/process/session(16KiB),USBcopy64KiB cap.
분기기록은 위치 전달 성공의 증거가 아니다. 빈파일도 미지원 증거가 아니다.

UI-ID6-r31.img:20,398,652bytes,파티션 제한 대비290,816bytes 여유.
SHA256:6f6150e3b602ca78685023d4f76ffb4dfb78ea31b03e7a7e781013e6984db957.
Ubuntu native/ARM,기존379시험 및 별도27시험,readonly Linux kernel/full-tree,
최종2145파일 hash 검증 성공. r30 대비 libiap.so/libid6native.so만 변경.
새 위치계측과 CarPlay 안정성은 실기 확인 필요. 문제 시 r30으로 복귀.
자동flash/승인우회/임의GPSenable 없음. raw로그/개인정보/VM암호 배포 안 함.

다른PC:codex/id6-r31-release-20261009 또는 id6-v5-r31.
docs/HANDOFF.md → docs/id6-r31-carplay-location-probes.md.
이전 GPS START/type14=GNSS요청 해석은 폐기:보관MCU 실제 실행에서 안내음 AUX제어.
