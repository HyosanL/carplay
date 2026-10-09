# r31 — iAP2 위치 요청 메타데이터 계측

2026-10-09. CAN0%/조도 기반 즉시 전환/아이폰 위치 전달·발열 개선은 미해결이다.
사용자 가정(보관 MCU/CAN의 주요 경로가 현재에도 유지됨)을 조사 기준으로 사용하되
현재 MCU0_00_94의 일치 또는 부트로더 동작이 검증됐다고 주장하지 않는다.

## 찾아낸 경로

bin/lylinkapp은 별도 executable(링크 base0x10000)이며 CreateiAP2와
SetiAPLogOutputFunc를 호출한다. 등록되는0x25d74 logger는 bx lr만 있는 no-op이다.
libiap.so의 info log flag도0이므로 기존 GUI APP 로그로 위치 요청을 모두 볼 수 없다.
전역 debug 활성화/인증·원문 좌표 로그 수집을 피하고 위치 module만 직접 관찰한다.

libiap.so 원본 signature 검사 후 다음 위치에 수동 관찰 코드를 삽입한다:

- 0x13fa8: location 수신 handler 입구, message ID만.
- 0x1407c: start callback 분기, sentence mask/update-rate raw값만.
- 0x1409c: stop callback 분기 도달.

원래 handler의0xFFFA/0xFFFC 처리·콜백·패킷·위치 feed는 바꾸지 않는다.
callback 분기 기록은 실제 callback이 존재/성공하거나 아이폰이 위치를 사용했다는 증거가 아니다.
ARM r0-r12/lr/flags와 errno 보존,원래 instruction 재실행 후 기존 코드 복귀.
기존 BSS는 zero로 보존하고 section table/file offsets를 이동하여 ELF metadata를 유지한다.
데이터 segment의 새 cave 실행 권한을 명시하며 export/relocations/기존 함수 주소는 유지한다.

## 수집

설정 진단 시작 때 /tmp/id6-location.bin을 새로 만들고 /tmp/id6-link.capture에
4byte session token을 쓴다. 기존 최대600초(monotonic)/수집 종료에 gate를 삭제한다.
계측 library는 gate가 있을 때만 16byte 고정 record를 기록한다.
process/session당1024회,16KiB. busy는 대기하지 않고 관찰을 생략한다.
로그 파일은 O_NOFOLLOW,append,기존 파일만 사용(O_CREAT 없음).
원시 좌표/NMEA/기기명/MAC/인증 bytes를 이 새 계측에서 읽거나 복사하지 않는다.
기존 APP/raw RX에는 식별정보가 들어갈 수 있으므로 전체 ZIP은 비공개 보관한다.

USB ID6-DIAG-NATIVE에 iap2-location.bin과 iap2-location-status.txt를 추가한다.
export는 binary 최대64KiB로 제한한다. 여러 프로세스가 library를 쓰면16KiB씩 기록할 수 있다.
시작/종료 경계에 이미 진행 중인 한 record가 남을 수 있다. record에는 좌표나 시각이 없다.
프로세스 재시작과 여러 writer로 인한 누락/경합을 배제하지 않는다.
gate 제거 실패/앱 비정상 종료 시에도 process당 기록 cap이 적용된다.
새 status의 enabled는 helper gate 준비 성공이며 실제 module 실행/프로세스 로드 증거가 아니다.
파일이 비어 있으면 요청 없음/미로드/분기 미도달/실기 계측실패를 구별하지 못한다.

재현: 정차 상태에서 진단 시작 → CarPlay 연결 → 내비 실행 → 정상 사용 →
정차 후 종료/USB내보내기. 주행 중 화면 조작하지 않는다. CAN 업데이트는 별도 세션으로1회.
PC: py -3 -m tools.analyze_iap2_location PATH/TO/iap2-location.bin.

## 검증/릴리스

별도27개 위치 probe/메타데이터 분석/안내음 명령/MCU/기존 event 분석 시험 통과.
gate 없음/cap도달/busy/새token/원본signature변경/원래주소 복귀/errno/BSS 보존 시험 포함.
Ubuntu native mock은 gate생성/종료삭제 및USB상태내보내기를 검증한다.
기존379 build 시험, Linux mksquashfs xz128KiB/readonly kernel/full-tree,
zkfw wrap/최종2145파일hash비교를 수행한다. 실제수치는 releases/id6-v5-r31/verification.json.
실기 libiap 동작/CarPlay 안정성과 새 binary 내보내기는 아직 사용자 확인이 필요하다.
문제 발생 시 r30으로 복귀할 수 있다. UI/차량 선택/밝기/화면끄기/MCU/CAN 파일은 변경 안 함.
CAN 시작 승인 우회/원시CAN주입/임의GPSenable/MCUdowngrade/자동flash 없음.

이전 GPS START/type14를 GNSS요청으로 본 해석은 폐기한다.
보관 MCU 실제 실행에서 type14는 내비 안내음 AUX 제어였다. carplay-can-followup 문서 참조.

다른 PC: codex/id6-r31-release-20261009 / id6-v5-r31, HANDOFF부터 읽는다.
