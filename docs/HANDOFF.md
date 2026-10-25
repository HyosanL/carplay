# 다른 PC / Codex 인수인계 — 2026-09-23

> **2026-10-25 r51 터널 USB 저장 수정판:** [수정·시험·주차 확인](id6-r51-tunnel-usb-file-abi.md).
> r50 전용폴더 빈 표식/다음 시작 차단의 파일 ABI 결함 수정. _FILE_OFFSET_BITS64,
> off_t8byte/dirent inode8·offset8·name19 정적검사＋원본 musl lseek64 인자 규격 일치.
> uint64 크기 비교로4GiB 이상 sparse 파일도10MiB 상한 우회 불가. runtime-file-abi.txt 내보내기 추가.
> 실제 r50 ARM 실패(+19)/옛+11 대조군 재현 후 r51 ARM12사례(64bit seek/크기/링크/재시작 gate) 통과.
> 회귀1618개/Ubuntu C12개(연속10회·실패재저장·저장후다음시작·번호/상한/무삭제) 통과.
> Linux mksquashfs xz128KiB/kernel 전체 비교/2247inode0770/최종2197SHA, 최종helper ARM 재검증 통과.
> r50 대비 lib/libid6native.so만 변경. GUI/FTU/BT daemon/libiap/홈 바로가기 등2196파일 동일.
> IMG build/id6-r51-20261025-180820-12578c/UI-ID6-r51.img,20431420bytes/여유258048.
> SHA645462d9ce8844036ae9a9cc59c160f62a9210b25a9f74d3574056f06df3eade.
> 기준 releases/id6-v5-r51/verification.json, arm-file-abi-verification.json. 실차 r51 반복저장은 미검증.
> 설치 후 정차 상태 시작→몇초→종료/저장→시작복귀를2회 확인. 기존 미완료000001 보호하여000002부터 가능.
> 실패보호 차단/64회차·10MiB상한/무삭제 유지. CAN0%/독립조도 미해결. 자동flash/main merge/raw업로드 없음.

> **2026-10-25 터널 조건 사용자 보충:** 시작 때 이미 전조등ON(이전 터널 출구 후 소등 지연 중).
> 다음 터널1개 통과 후 저장했으나 다시 시작이 안 떠서 추가 수집 못함.
> 최초밝기38/+37.470초8D01은 새 터널 진입·신규 점등 증거가 아니다. 입구/출구 상대시각은 미확정.
> 새 시작 차단은 미완료 회차 보존(tunnel_mode3 && !tunnel_exported) 동작과 일치.
> 안전장치만 해제해 기록을 버리지 말 것. 전용 저장 ABI부터 수정/ARM32 시험 후 완료→재시작 검증 필요.
> 이 보충 턴도 상황 분석/로컬 문서 갱신만 수행. 앱 소스/IMG/릴리스 변경 없음.

> **2026-10-25 r50 첫 터널 로그 / 전용 보관 실패 발견:** ignored
> build/device-logs/20261025-r50-tunnel-01/analysis.md, inspect_capture.py, reproduce_archive_abi.py 참조.
> 약60.848초/유효313프레임/drop0. 시작 밝기38, +37.470초8D01/밝기38 요청, 밝음 복귀 기록 없음.
> 시작 전 IAP512bytes에는 mask7/rate4/해당 callback없음. 구간 IAP0bytes; 속도4/gyro5·GPS loss 미입증.
> 터널ZIP은 소유표식뿐/COMPLETE없음, 일반ZIP에는 현재 기록 보존＋export ERROR. 실차 반복저장 합격 아님.
> 배포 ARM helper readdir d_name+11, 원본 musl GUI+19 불일치 확인. 실제 ARM helper emulation에서
> offset19 entry를 주면 자기 디렉터리를 파일로 검사하다 복사 전 실패 재현. offset11 대조군 통과.
> lseek도 helper32bit 인자 vs 원본64bit ABI 불일치. GNU glibc ARM 빌드/실기 musl ABI 교정 필요.
> Ubuntu64 native harness만으로 ARM32 libc ABI까지 검증한 것은 아님. 아래 r49/r50 시험통과와 구분.
> 이 턴은 분석/로컬재현만. 새IMG/런타임수정/릴리스 없음. 저장 수정 전 추가 터널 반복시험 권하지 않음.
> 시작 전조등ON은 위 사용자 보충으로 확인. 실제 진입/출구 상대시각은 미확정. 원본 ZIP 공개 업로드 없음.

> **2026-10-25 r50 홈 바로가기 실차 표시 확인:** 사용자 ‘잘 뜨네’ 보고＋새 ZIP의
> home-link-status.txt에서 lookup=owner_noload/button_picture_api=1 확인. GUI 소유 핸들 fallback 실제 사용.
> 마지막 snapshot은 type0/home1/page0/show0(그 시점 바로가기 숨김)이며 연결 중 수치 기록은 아님.
> 홈 표시 성공은 사용자 직접 확인. 조그 실행/선택색/AA/터널 반복저장은 이 보고만으로 검증하지 않는다.
> 원본 ZIP/로컬 분석: ignored build/device-logs/20261025-r50-home-shortcut/; 공개 업로드 없음.
> 아래 ‘미확인’은 r50 배포 당시 기록. 이번 ZIP의 RX/iAP는0bytes이므로 CAN·터널 신호 판정 불가.

> **2026-10-25 r50 홈 CarPlay 바로가기 누락 수정 후보:** [증거·수정·실차 확인](id6-r50-home-link-shortcut.md).
> 사용자: CarPlay 자동 진입 정상, 홈 바로가기만 안 보임. BT OFF 증상과 구분.
> dlsym(NULL)만 사용하던 getter 조회가 RTLD_LOCAL GUI/PLT 호출에서 실패하는 것을 Linux에서 재현.
> 실패 때만 GUI 소유 PLT의 dladdr 경로＋RTLD_NOLOAD 핸들에서 getter 조회, 즉시 참조 해제.
> 새 GUI/투사 연결 로딩·GLOBAL 승격 없음. global 성공 경로와 연결 family1..4/기존 표시 gate 유지.
> 회색 기본/터치 누름·조그 선택 빨강/연결 해제 숨김, 터치·가운데 누름으로 기존 투사 화면 복귀.
> USB home-link-status.txt에 lookup/type/home/page/show-request/API 관측값 추가. 실제 그림 표시 증거 아님.
> 회귀1618개＋Ubuntu12 C harness/실제 loader scope 시험 통과. 실차 원인·r50 표시 성공은 미확인.
> r49 대비 lib/libid6native.so만 변경. GUI/FTU/BT daemon/libiap/자동 투사 진입 등2196파일 동일.
> r49 터널별 보관 유지. Linux kernel2247inode0770·전체2197SHA·최종추출 통과.
> IMG build/id6-r50-20261025-140516-9fd876/UI-ID6-r50.img,20427324bytes/여유262144.
> SHA9776981aa58865e4d0d92ff42d2efc4156a82cd0bf20d0f7f1f06475d003d35a.
> 기준 releases/id6-v5-r50/verification.json. CAN0%/독립조도 미해결; raw ZIP 비공개/자동flash·main merge 없음.

> **2026-10-25 r49 여러 터널 회차별 USB 보관:** [사용법·검증·한계](id6-r49-multi-tunnel-archives.md).
> r48의 터널 버튼/UI를 유지하고 USB에 ID6-TUNNEL-000001, 000002… 독립 폴더를 생성.
> 완료된 회차는 덮어쓰지 않으며 재저장은 같은 회차에 수행. 재부팅 후 기존 번호 다음으로 이어감.
> USB마다 숫자 이름64개/회차10MiB 상한, 자동삭제 없음. 미완료·외부 파일도 보호.
> 저장 실패 시 현재 회차를 RAM에 유지하고 다음 측정 차단; USB 재저장 성공 후 새 시작.
> 재부팅/전원차단은 RAM 미저장 기록을 잃을 수 있음. 한 회차 최대600초, RX/events 각4MiB.
> 터널 비교에는 모든 ID6-TUNNEL-* 폴더를 함께 비공개 ZIP 전달; COMPLETE 없는 폴더는 미완료.
> 일반 ID6-DIAG-NATIVE는 최신 스냅샷으로 유지되므로 여러 회차 보관용으로 혼동하지 말 것.
> 회귀1618개＋Ubuntu C harness11개(연속10회·USB실패/재시도·재부팅번호·64개 상한) 통과.
> r48 대비 lib/libid6native.so만 변경. GUI/홈/설정/BT daemon/libiap 등2196파일 동일.
> 실제 Linux kernel2247inode root:root0770/전체2197파일 SHA/최종추출 검증. 실차 r49는 미검증.
> 최종 IMG/해시/크기: releases/id6-v5-r49/verification.json. CAN0%/독립조도 미해결.
> 자동flash/main merge 없음. 공개 첨부는 IMG/체크섬만; raw device ZIP은 ignored 로컬만.

> **2026-10-24 r48 터널 전용 측정 버튼 / 시간·언어 조그 확인:** [동작·시험·한계](id6-r48-tunnel-measurement.md).
> r47 UI/왼쪽 홈복귀를 유지하고 설정 시스템12번째 버튼800023 ‘터널 진입 시작’을 추가.
> 첫 클릭은 기존 세션 내보내기 후 새 bounded수집, 두번째 클릭 종료/USB저장. 조그/터치 동일 콜백.
> USB실패 시 완료 세션을 지우지 않고 같은 버튼으로 재저장; 성공 후 새 측정 가능.
> 600초/RX·events각4MiB/직전1개 유지; 수동종료·대기중취소·시간종료 시험. 설정 UI timer5648은 pause시 해제.
> tunnel-session.txt / tunnel-signals.tsv(64개 앱 수신키별 최초·최종 prefix/변화횟수/monotonic시각) 추가.
> CarPlay LCP1 요청 start/stop/mask/rate는 r47 관측시각 사용. 시작 전 IAP 메타데이터도 별도로 보존.
> raw CAN ID나 아이폰 GPS fix/lost/터널 flag 수집이 아님. raw로그/상한·overflow/drop 수와 함께 해석.
> 기존 시간/언어 ARM분기48시험: 연월일시분 편집, 형식/확인까지 이동, 언어15항목 개별 선택/확정 경로.
> 최종 GUI에서도 별도48시험 필수. 실차 저장/폰 활용을 입증한 것은 아님.
> 설치 파일/최종hash/크기/회귀 결과는 releases/id6-v5-r48/verification.json을 기준으로 한다.
> r47 릴리스는 acef6d42f9e95e95ed39bd73aaf1fcaf7d006516, 기존 공개 IMG/체크섬 그대로 유지.
> r48도 libiap/BT daemon/홈/MCU/CAN/실험 기어·조향모델 보존. CAN0%/독립조도 미해결; 자동flash 없음.

> **2026-10-24 r47 설정 조그 UI / 왼쪽 밀기 홈 복귀:** [구현·시험·한계](id6-r47-settings-and-left-home.md).
> 사용자가 사진 대신 시뮬레이션 요청. 6설정FTU의204개 장식 상태를 투명 테두리로 교체,
> primary1920x720의34개 장식 좌표를 실제 레이블/슬라이더/버튼에 정렬. 원래 입력/콜백/범위 유지.
> 주 설정45선택·편집 상태 미리보기. 날짜 확인 버튼은 후순위 그림에도 보이도록 바깥 여백 포함.
> 설정에서 왼쪽 밀기=편집 종료→좌측 탭→홈. 내비/통신/미디어 하위는 기존 Back콜백 재사용.
> BT/음악/동영상 등 명시 native whitelist만 홈복귀. CarPlay/카메라/통화/공장/키보드/미확인 앱 제외.
> 기존 libiap는 변경하지 않고 LCP1 요청 start/stop/mask/rate를 GUI worker 관측 monotonic시각과 함께 기록.
> 이 시각은 아이폰 사건시각/GPS fix-lost가 아니며, 터널 flag는 미식별. 밝기 자동전환 변경 없음.
> 최신 r46 실차 기어 재현에서 D33/R32/N34/P31, 조향 좌27/우1074/중앙541..543 확인.
> 기존 P34/조향모델은 이번 UI판에서 변경하지 않았으며 후속 교정 필요. 폰 수신/활용 증거는 없음.
> 최신 원본 ZIP/개인 분석은 ignored build/device-logs/20261024-r46-maneuvers/ 에만 보관.
> r47 IMG=20,423,228bytes, 여유266,240; Linux kernel2,247inode0770/최종2,197SHA 검증.
> 최종 artifact/source/test 수치는 releases/id6-v5-r47/verification.json. 실차 UI/틸트 검증은 미완료.
> libiap/BT daemon/MCU/CAN/홈 그림 보존. CAN0%/독립조도 전환 미해결; 자동flash/main merge 없음.

> **2026-10-24 r45 실차 BT 복구 확인 / r46 좌우 틸트 후보:** [증거·구현·검증](id6-r46-horizontal-jog.md).
> 사용자 BT연결/CarPlay진입 보고＋실제FD91/P1write/IS ON처리 확인. 이전 BT미확인 문장은 역사기록.
> 새ZIP의 일반진단 session_start_epoch=0, RX미수집.8단계 기어/핸들/사이드브레이크 및 폰 송신은 검증불가.
> 최종yaw word540/gear31/flags4만존재;31=P나 미수신speed를 추정하지 않는다. rawZIP ignored로컬만.
> r46은 보관CAN267/원본공개구현 대조의43좌/44우 밀기를 설정 좌↔우 및 홈 페이지로 연결.
> 기존 활성앱guard 이후만 처리, 회전/중앙누름·기존확인절차 보존. 설치CAN44 실제틸트 수신은 미확인.
> 첫BT IS ON후 프로세스당1회 자동진단 worker예약.수동선택우선,600초/RX·events각4MiB/직전1개 유지.
> 최종설치IMG/검증수치/해시는 releases/id6-v5-r46/verification.json 참조. 실제기기r46 검증미완료.
> 정상판0770/Linux kernel/inode/hash gate 유지, libiap/BT daemon/MCU/CAN 변경없음. 조도/CAN0% 미해결.

> **2026-10-24 r45 통합 설치 후보:** [BT 권한＋설정 조그](id6-r45-bt-and-settings-jog.md).
> 정상r31/r36 대비 빠진 실행권한0770을 복구하고 시스템 우측5개 제한을11개 실제 버튼으로 교체.
> 중앙누름만 기존 onClick 실행, 회전은포커스만. 좌측 터치/onResume·뒤로복귀의 잔여 선택/편집 상태 정리.
> 기본1920x720 settingsActivity 대상. 다른 탭의 원래 편집·미확인 물리 틸트 키는 바꾸지 않음.
> 회귀1528시험＋Ubuntu5 C harness/kernel2202inode권한/final2153hash 통과. 실차 BT·조그 검증은 미완료.
> build/id6-r45-20261024-191154-c303e7/UI-ID6-r45.img;20,415,036bytes/여유274,432.
> SHA ec6969350187d364dfe1fbe26bf764d6810cb2ae136ce0f9e88d6df4d90af390.
> r43 대비8파일 내용만변경(GUI/helper/설정FTU6). libiap/홈/폰연결라이브러리 등2145파일 동일.
> BT 부팅 표식r43 유지. r44는권한단독로컬검증본이며 선행설치불필요, 설치에는r45만 사용.
> IMG/체크섬만공개. raw ZIP로컬유지, main/자동flash없음. CAN0%/독립조도 미해결.

> **2026-10-24 r43 실차 실패 분석 / r44 권한 복구:** [증거·수정·검증](id6-r44-executable-permissions.md).
> r43 BT worker2회 모두 FD=-1,10초 대기 초과. 스위치와 재시도는 실행, write/IS/ST0회.
> 실제 IMG inode 비교: 정상r31/r36 blink/lylinkapp0770, r41/r43은0664로 실행 불가. SHA만 본 검증의 누락.
> r44는 r43의2,153파일 내용 모두 그대로, root:root0770 복구. 부팅 표식r43 유지가 의도된 동작.
> Linux 실제 exec errno13 재현, kernel2202개 inode권한/소유권, final2153hash 통과. 회귀1507시험.
> build/id6-r44-20261024-184625-32306a/UI-ID6-r44.img;20,415,036bytes/SHA b8cc7083...841c54fb.
> BT 실차 복구 미확인; 정차 BT/CarPlay 확인 후 USB종료/내보내기. raw ZIP은ignored build/device-logs만.
> **새 실차 UI 피드백:** 설정 좌측/우측 조그 전환 불완전, 우측 시스템은5개까지만 이동. r44에는 미수정.
> 원본 callback26b24c, global tab+2f4/rightMode+385/rightIndex+388, system forward26be88에max4 확인.
> CAN0%/독립조도 미해결. 자동flash/main merge 없음. IMG/체크섬만공개, 전체트리ZIP공개보류 유지.

> **2026-10-24 r43 BT 전원 시험 설치판 / 설정 빈 블록 수정:** [변경·시험·한계](id6-r43-bt-power-trial.md).
> 사용자 요청에 따라 실제 설치 IMG 생성. 설정6개 FTU의30개 불투명 확인 표시를 투명 테두리로 교체,
> 버튼 텍스트·콜백 보존. 아래 UI 검토본의 홈/하위 조그 루트 프레임 수정도 포함.
> 원본 BT serial 준비 대기2.5→10초; 실패 종료 확인＋FD 없음＋OFF＋사용자 클릭에서만 원본 init 재시도.
> 부팅부터 worker/click/serial/write/IS/ST 메타데이터64KiB＋이전1개. 진단 시작 없이 종료/내보내기로 수집.
> r42 libiap/속도·실험 yaw 유지. BT FTU/daemon·MCU/CAN·페어링 변경 없음. 실차 원인/복구 미확인.
> 1,479시험＋Ubuntu4 C harness, Linux xz/128KiB/kernel/full-tree/final2,153hash 통과.
> IMG20,415,036bytes/여유274,432bytes/SHA bc28d427...57ad9e7.
> build/id6-r43-20261024-144013-fdef34/UI-ID6-r43-bt-test.img; releases/id6-v5-r43 메타데이터.
> 설치 후 정차 BT켜기→필요시10초 후1회 재시도→성공/실패 ZIP내보내기. 초기화/페어링 삭제 필요 없음.
> CAN0%/독립조도 미해결. 자동flash/main merge 없음. 아래 'IMG 없음'은 이전 UI 단독 검토 당시 기록.

> **2026-10-24 조그 테두리 UI 수정 / 설치 IMG 없음:** [설계·검증·미리보기](id6-focus-overlay-2026-10-24.md).
> 라디오 그림 대신 일반 루트 컨트롤 하나로 제목 프레임 표시. action45로 실제 checkedID 전달.
> 홈/하위/해상도/shortcut/blank/터치 취소·복귀 검증. ARM/FTU524시험 및 Ubuntu3harness 통과.
> build/id6-focus-review-20261024-120312-6a61cb/ 에 최종 검토 트리/갤러리/검증. 실기 미확인.
> `focus_overlay=True` builder＋id6_focus_ui.apply를 함께 적용. libiap/BT/MCU/CAN 변경 없음.
> BT OFF 고착은 여전히 미해결. 이번 UI 검토본은 IMG·릴리스·장치 쓰기를 만들지 않음.

> **2026-10-24 사용자 증상 재정정 / BT 전원 경로 조사:** [직접 스위치 분석](bluetooth-power-switch-2026-10-24.md).
> 휴대폰 페어링 문제가 아니라 헤드유닛 BT 스위치 자체 OFF→ON 불가. r31 복구 정상, 실패 r41 ZIP 없음.
> 실제 클릭 ID20011→power_on→AT#P1→BT serial write 경로 r36/r41 ARM12시험 동일.
> 포트 없음/전송 실패에도 설정만 저장하고, 응답 없이 ON을 만들지 않는다. BT서비스/IS·ST RX 실제 증거 미확보.
> **아래 r42는 별도 iAP 교착 후보일 뿐 이 전원 스위치 증상의 원인·복구를 입증하지 못했다.**
> 이번 조사는 offline audit/test/doc만 추가. 앱/IMG/페어링/기기 설정 변경·새 릴리스 없음.

> **2026-10-24 r42 Bluetooth 회귀 수정 후보:** [비교/재현/수정/검증](id6-r42-bluetooth-bootstrap.md).
> 사용자 r41 BT OFF/켜기불가, r31복구 정상. 기존 r35/r36 ZIP의 CarPlay 연결/영상 시작 재확인: 마지막 정상 로그r36.
> r41이 다른 iAP 세션 종료에도 송신 잠금을 먼저 기다리는 결함을 ARM에서 재현(30k명령/1666yield).
> r42는 BT 초기 identity/wait/tick/free를 원본 통과, foreign-close 잠금 우회 및 동기 callback 자기교착 수정.
> 속도/실험 회전율 유지. r41 대비 libiap.so만 변경, UI 등2,152파일 동일. 설정/페어링/MCU/CAN 안 바꿈.
> 관련1,427시험＋별도speed-only28시험, Ubuntu/Linux/kernel/최종2,153hash 통과.
> IMG20,443,708bytes, 여유245,760bytes, SHA8c4d2fe6...799f86d. releases/id6-v5-r42 참조.
> **코드 교착 재현≠r41 실차 원인의 직접 증거; r42 BT 복구/폰 활용도 실차 미확인.** r41 사용 중단 권고.
> 첫 확인은 정차 BT켜기/CarPlay 연결만. 실패하면 사용자가 정상 확인한r31. 초기화/페어링 삭제 요구 안 함.
> 순정버전 unknow versi는 BT버전 아님. CAN0%/독립조도 미해결, raw로그 로컬만, main/자동flash 안 함.

> **2026-10-21 r41 사용자 승인 회전율 전송 실험판:** [설계/제한/시험 방법](id6-r41-yaw-experiment.md).
> 사용자가 미교정 모델의 실전송 실험을 명시 승인. 이전827시험/시뮬레이션을 합격으로 바꾼 것이 아님.
> r39와 UI 등2,151파일 동일. libiap/native helper 두 파일만 변경. gyro21 광고＋같은 세션 요청5에서만
> PAGCD 최대5Hz; 기존 speed20/요청4/PASCD1Hz 유지. 500ms/200ms 최신성·동기/기어/세션/범위 차단.
> word536/1.05도/조향비15/휠베이스2.69 등은 실차 미교정 가정. X/Y0도 평면 가정, 실제 자이로 아님.
> 아이폰GNSS fix/lost를 못 받으므로 GPS 끊길 때만 사용/송신한다고 주장하지 않는다.
> 로그에 carplay-yaw.status80byte/vehicle-yaw.bin48byte 추가. 요청·시도는 USB에서 확인 가능, 폰 수신/활용 미검증.
> Linux/kernel/2,153hash 검증 IMG20,443,708bytes, 여유245,760bytes, SHA6e8e4e22...98f3da.
> 관련1,417시험/별도speed-only ARM18시험/Ubuntu native·홈UI harness 통과. 실차 검증 아님.
> releases/id6-v5-r41 참조. 자동flash 없음. CAN0%/조도 전환 미해결. raw로그 공개 업로드 금지.
> 아래 적용보류/새IMG없음은 명시 승인 전의 역사 기록. r40 뒤로 UI 초안은 r41에 포함하지 않는다.

> **2026-10-21 속도＋조향각 추정 모델 / 실차 적용 보류:** [모델·시뮬레이션·결과](steering-yaw-simulation-2026-10-21.md).
> 사용자가 추정 실험 및 쓸 만하면 적용을 승인. 수치 모델/별도 동역학 기준/13시나리오·96스트레스·18차단 시험 구현.
> 명목 교정 일치 시 커브 오차 감소. 영점0.5word 오차 가정은90km/h30초에서 방향약5°·경로약33m 오차.
> 모델 경로 적분 예시이며 실제 아이폰 내비 오차 예측 아님. source영점/도수/조향비·실제yaw·축 검증 없음.
> 827시험 통과와 실차 적용성을 구분. 조건부 적용 판단은 불합격: gyro광고/송신·새IMG/릴리스/flash 없음.
> 기존 r39 앱/CarPlay 속도·UI 보존. 결과는 build/steering-yaw-sim-20261021-reviewed/. raw로그 업로드 금지.

> **2026-10-20 조향각 CarPlay 요청 / 송신 미활성:** [원본 경로와 남은 조건](steering-carplay-route-2026-10-20.md).
> D0/11은 원본 GUI166bec에서÷18 후 후진선 이미지 선택에 사용. degree/직진 영점은 미교정.
> 공개 SDK에서 PAGCD 축별degree/sec 형식 확인; 직접 steering 필드는 현재 경로에서 미식별.
> 원시 word를 gyro/heading으로 보내지 않음. 다음은 실차 각도 교정 + yaw 공급원 또는 승인된 차량 모델 필요.
> PC 분류기/오프라인 audit만 보완,456시험 통과. 기존 속도 runtime/앱 바이너리·IMG·릴리스 변경 없음.

> **2026-10-20 웹 CAN 대조 / r40 UI 초안 (새 IMG 없음):**
> [CAN 원문 대조·정정](can-web-crosscheck-2026-10-20.md), [뒤로 카드 초안](id6-r40-back-review.md).
> 보관 C4/302→state+1e→D0/11 BE16 sender와 과거 실기 RX49프레임 추가 확인.
> 이전11/02 selector 분류 오류 정정. 각도 degree/영점/부호·CarPlay 전송은 미검증으로 차단 유지.
> PDC/방향지시등/주행거리·연료/날짜·시간 등 웹과 코드 대조. 독립조도/GNSS fix 미식별.
> r39 주황 back은 커뮤니티 금속 화살표로 교체한 r40 초안; 새 IMG/릴리스/장치 쓰기 없음.
> 설치용 최신은 아래 r39. CAN0%/터널 지연 미해결. raw 로그는 로컬에만 보관.

> **2026-10-20 r39 Linux IMG 검증 완료 / 실기 미검증:** [바로가기/뒤로 수정](id6-r39-shortcuts.md),
> [보관 CAN34개 ID 목록](can-signal-catalog-2026-10-20.md).
> 연결 바로가기 기본회색/누름·독립조그선택 빨강. 내비 카드의 기존 하위메뉴 보존.
> 뒤로는 원본 ID6 주황 controller arrow를 카드에 조합. MCU/CAN/속도 libiap 변경 없음.
> IMG20,439,612bytes, 여유249,856bytes, SHA56ff7894...2dd8. Linux/kernel/2,153hash 통과.
> PC/Ubuntu 검증과 실제 기기 동작을 구분한다. 최종 수치·해시는 releases/id6-v5-r39 참조.
> CAN의0xC4/302 각도후보는 미식별이며 검증된 타각으로 송신하지 않는다.
> 독립조도/GNSS 공급원 미확인, CAN0% 미해결. 이전 r38 바로가기 동작 설명은 r39가 대체.

> **2026-10-19 r38 실차 UI 피드백 수정:** [변경/검증 범위](id6-r38-home-polish.md).
> 홈/하위 메뉴 조그 선택 좌표 동기화, 뒤로 glyph 확대, 연결된 CarPlay/AA의 홈 바로가기,
> 순정 car6종 root 배경 복원. 속도용 libiap은 r37 동일. 새43개 ARM/UI 시험 및 Ubuntu
> native UI harness 검증. 실기 테두리·회색 바 해소/AA 동작은 설치 후 확인 필요.
> codex/id6-r38-release-20261019 / id6-v5-r38; 최종 IMG 수치·해시는 해당 릴리스 verification 참조.
> CAN0%/독립 조도 미해결. 보관 CAN 분석과 설치 CAN44의 동일성을 혼동하지 않는다.

> **2026-10-12 PSdZData 용량 정리:** 사용자 요청으로 Downloads의137.7GB Full7z만
> 영구 삭제. 2719/2720 BIN/XML 원본4개, 원본 추출 리소스, UI/IMG 모두 보존.
> 원본 SHA 대조 및193개 UI/추출 시험 통과. [보존 위치/삭제 기록](psdzdata-local-extraction.md).

> **2026-10-11 r37 속도 송신 실제 앱 연결 / 설치 후보 (최신):**
> [연결 경로와 실차 확인](id6-r37-speed-integration.md),
> [MCU/CAN 센서 재조사](coprocessor-sensor-audit-2026-10-11.md),
> [릴리스 검증](../releases/id6-v5-r37/verification.json).
> 사용자가 실제 P→R→D를 확인: D0/4354의34=P,32=R,33=D.31은 미확인으로 차단.
> 검증된 D0/4355 km/h→고정32byte IPC→원본 CarPlay owner-loop→FFFB 송신 연결.
> 원본 identity를 보존해 speed-only 광고; 같은 세션의 명시적 FFFA/4 요청 때만 최대1Hz.
> GNSS 없어도 차량 속도는 전송 후보. 아이폰 수신/내비 활용은 아직 실차 미검증.
> UI와 나머지2143파일 r36 동일; libiap/native helper만 변경. Linux/kernel/2145hash 통과.
> IMG20,410,940bytes, 제한20,689,468bytes, SHA83d9d294...9c95.
> codex/id6-r37-release-20261011 / id6-v5-r37. main 변경·자동 플래시 없음.
> GNSS fix/lost·독립 조도 공급원은 여전히 미식별. CAN0%/조도 전환 해결 주장 금지.
> 아래 '미설치/새 IMG 없음'은 이전 코어 개발 시점의 역사 기록이며 r37에 의해 대체됨.

> **2026-10-11 터널 단서 / 속도 프레임 브리지 (미설치):**
> [GNSS 재조사와 연결 범위](tunnel-signal-and-speed-bridge-2026-10-11.md).
> 최신 r36 inventory에서 실제 GNSS fix/lost 공급원 미식별. DMSDP GPS 코드는 발견했지만
> 차량 센서 또는 CarPlay 아이폰 수신으로 확정하지 않음. 8D+주행만으론 터널 확정 불가.
> native owner_vehicle가 validated channel5/D0/4355만 기존 sender로 연결.
> 실제 owner-loop/IPC/PRND 미설치, 새 IMG 없음. 300초 지연·연속 터널 예외 기록.

> **2026-10-11 속도-only 광고 패킷 구현 (미설치):**
> [구현과 설치 조건](carplay-speed-advertisement-2026-10-11.md).
> native1D01 rewriter: 원본 identity 보존, component22/sub20 및 FFFB/FFFA/FFFC 추가.
> GPS17/18 미광고, 기존22/길이오류/중복/버퍼충돌 거부, source/owner proof 없으면 차단.
> Ubuntu sanitizer/ARM137시험 통과. build/carplay-speed-core-a0228dfa/libid6speed.so.
> 실제 app hook/기어 공급원/식별 승인/아이폰 속도 수신 미확인. 새 IMG 없음, r36 유지.

> **2026-10-11 CarPlay owner 연결 코드 / 이전 queue 분석 정정:**
> [원본 실행 근거와 남은 작업](carplay-owner-integration-2026-10-11.md).
> ReceiveIAPTransportReady22a48→mode3/Create→CP state462cc+4→delegate22d0c→SendiAPMessage.
> 별도 bootstrap state462d4와 구분. SendiAPMessage 원본11484/14790은 bytes를 복사한다.
> 기존 상수 constructor mock의 "버퍼 무시" 결론 폐기. owner-thread/lifecycle C adapter 추가.
> Ubuntu/ARM 원본 mock queue 검증이며 실제 앱 hook/광고/기어 공급원/실기 송신은 미완료.
> 새 IMG 없음. 현재 r36 유지; CAN0%/독립조도 미해결. 아래 역사 기록보다 이 정정이 우선.

> **2026-10-10 native 속도 송신 코어 구현 (미설치):** [구현/근거/다음 연결 작업](carplay-native-speed-core-2026-10-10.md).
> C PASCD/FFFB packet + 요청/start/stop/reconnect/최신성/콜백 호출. Ubuntu sanitizer 및 ARM 실행,
> pinned 원본 raw API를 통한 mock 송신 검증. 실제 vendor event-loop/광고/기어/물리단위 연결 미완료.
> 새 IMG/실기 송신 없음. r36 tag19는 mode가 아니라 config+110필드로 PC decoder 정정.
> tag21/22 object+e8가 실제 mode 입력(config+40)이다. raw enum/WiFi 의미는 미확정.
> CAN 보관 MCU 상위4C dispatch도50/01 중계 확인; 앱 명령 수정 근거 없음. CAN0%/조도 미해결.

> **2026-10-10 r36 세션 진단 후보:** [추가값/검증](id6-r36-session-diagnostics.md).
> Create/Start/Destroy bounded mode·delegate 존재, location parent sessionbyte·callback,
> control transport sessionbyte 추가. 좌표/포인터/인증bytes/센서송신 없음.
> location1024+route256+session128=22KiB/process/capture; 기존600초/USB 제한 유지.
> 실제 무선 세션/속도송신은 미확인. 연결 전 진단 시작→연결/내비→해제·재연결→내보내기.
> 패키징 최종 상태는 releases/id6-v5-r36/verification.json 참조. CAN0%/조도 미해결.
> Linux IMG 완료:20,406,844bytes/여유282,624bytes, SHA0c9132da...9483c7.
> Ubuntu native/ARM, 기존120+새70+빌드379시험, kernel/full-tree 및2145hash 통과.
> r35 대비libiap/native helper만 변경, UI/나머지2143파일 동일. 실제기기 r36 미검증.

> **2026-10-10 송신 ABI 심화:** [원본 실행 근거/남은 gate](carplay-transport-abi-audit-2026-10-10.md).
> control header/TLV/5인수 transport callback, raw API가 header를 만들지 않음 확인.
> app delegate25d48→state+13c, 등록26940/해제26a3c. r3 userdata는 callback주소로 덮어씀.
> libcarplay SendiAPMessage는 추적 경로에서 buffer/length를 queue에 넘기지 않음.
> identity parameter24는 WiFiWirelessCarPlay, 위치 광고 증거 아님. 112관련시험, 새IMG/실기송신 없음.

> **2026-10-10 차량/휴대폰 양방향 조사:** [신호 분류와 전송 준비](vehicle-carplay-signal-directions-2026-10-10.md).
> 아이폰 lux 수신 경로 미식별. SensorKit 연구 권한/24시간 지연으로 실시간 대안 아님.
> 원본 ARM 속도/RPM/외기온 변환 검증. 속도 host route는 요청/단위/기어/세션/신선도/ABI gate 유지.
> 51 관련시험 통과. 실제 앱 송신 삽입/새IMG 없음. 현재 검증된 독립 조도 입력 없음.

> **r35 실기 이후 공급자 조사:** [근거/빠른 적용 순서](carplay-provider-next-step-2026-10-10.md).
> 연결·영상 시작과 위치요청ID1/2/3을 관측. 시작callback NULL, 위치송신 미관측.
> 원본 생성자가callback을NULL로 초기화함을 ARM 실행 재현. 공개location setter 미발견.
> NULL을 채우는 것만으로GPS가 생기지 않음. 좌표/타각 공급원 미식별, 속도단위/광고/전송ABI 검증 필요.
> tools.audit_carplay_location_provider 및tests/test_carplay_location_provider.py, 3시험 통과.
> 앱/MCU/CAN 변경·새IMG 없음. r35 유지, rawZIP 공개 업로드 금지.

> **2026-10-10 r35 CarPlay 개선 진단 후보:** 사용자가 r34 업데이트 후 CarPlay 불가 보고.
> r34 식별 TLV 함수 0x1043c 계측의 원본 push 재현에서 fp(r11)가 누락되어
> 스택이 4bytes 달라지는 오류를 로그 OFF/ON 양쪽에서 재현했다. 이전 시험은 스택 비교가 부족했다.
> r35는 fp 저장을 수정하고 식별/센서요청/control·raw 전송 콜백 등 r34 확대 로그를 유지한다.
> 원본과 6개 entry의 스택/레지스터 및 TLV 함수 전체 실행·복귀·스택 인수를 비교한다.
> UI/기존 CAN·차량·부하 진단 유지. 상세 [수정 근거/검증](id6-r35-carplay-recovery.md).
> r34 설치 중단. r35 실기 연결 성공은 아직 확인되지 않았다. CAN0%/조도 전환 미해결.
> codex/id6-r35-release-20261010 / id6-v5-r35; releases/id6-v5-r35/verification.json.

> **2026-10-10 r34 CarPlay 경로 계획 진단:** [항목별 가능성/단계/시험](id6-r34-carplay-route-plan.md).
> 지원 광고 metadata·항목ID별 요청·callback·control message 생성/전송/복귀를 관찰.
> 새route256과 기존location1024records quota 분리. payload/좌표/인증bytes 저장·주입 없음.
> 전체 광고 subtype/별도raw API/IPC 및 아이폰 수신·활용은 미확인. 송신 완성본 아님.
> 속도부터 source/units/encoder/요청/폰수신 gate를 검증. GNSS OFF/배터리 개선 보장 없음.
> UI/MCU/CAN/밝기/화면 유지. CAN0%/조도 미해결. 릴리즈 verification 참조.
> codex/id6-r34-release-20261010 / id6-v5-r34. 관련107+기존379시험, Ubuntu native/ARM,
> Linux readonly/full-tree 및 IMG2145hash 검증. IMG20,406,844bytes, 여유282,624bytes.
> releases/id6-v5-r34/verification.json / static-route-audit.json. 실제 수신·활용 미확인.

> **2026-10-10 r33 종합 진단:** [한 세션 수집/미식별 후보](id6-r33-wide-diagnostics.md).
> RX 전체 + D0/8B/8D 후보 변화/빈도/monotonic 도착 간격, CarPlay lifecycle/위치 callback,
> IIO 조도/자기장/회전 속성·thermal/power·CPU/memory/input/wireless를 bounded 수집.
> 값 변화만으로 타각/기어/온도/방위를 식별하지 않는다. raw CAN/아이폰 내부상태는 안 보인다.
> 기존 UI/MCU/CAN/밝기/화면 유지. 송신/CAN0%/조도 해결 미완료. 상세검증은 릴리즈 참조.
> codex/id6-r33-release-20261010 / id6-v5-r33. 관련62+기존379시험, Ubuntu native/ARM,
> Linux readonly/full-tree 및 IMG2145hash 확인. releases/id6-v5-r33/verification.json.
> IMG20,402,748bytes, 제한보다286,720bytes 작음. 실기 r33 미검증; 자동 설치 안 함.

> **2026-10-09 r32 후보:** [위치 송신 준비/콜백 계측](id6-r32-location-preparation.md).
> 실제 r31 ZIP에서 iAP2 0xFFFA/mask7/raw4 요청 도달 확인. 좌표 송신은 미확인.
> 호스트 송신 준비 계약은 실제 기기 transport가 아님. 새 후보는 callback 존재/호출/복귀와
> 읽기 전용 device-name 목록을 수집. CAN UART9/9 두 회, 승인0; 우회/강제전송 없음.
> 55 관련시험/기존379시험/Ubuntu native mock 통과. Linux kernel/full-tree 및 IMG2145hash 검증.
> releases/id6-v5-r32/verification.json 참조. 실제 송신/기기 r32 확인은 미완료.

> **2026-10-09 r31:** [iAP2 위치 module 수동 관찰](id6-r31-carplay-location-probes.md).
> lylinkapp의 iAP logger는 no-op,info출력 disabled. 전역로그 활성화 대신 libiap 위치handler 계측.
> 진단시작/종료 gate, 요청ID·mask/rate만1024records/process/session,새 iap2-location.bin export.
> 좌표/인증bytes 수집·전송 안 함. 위치 전달/열 개선/CAN0%/조도 전환 모두 미해결.
> 새27시험+기존379시험, 실제 IMG검증은 releases/id6-v5-r31/verification.json 참조.
> UI3+3/차량선택/화면끄기/밝기 유지. main 변경/자동flash 없음.

> **2026-10-09 CarPlay 조사 정정:** [주행 로그 및 안내음 명령](carplay-can-followup-2026-10-09.md).
> 실기 CarPlay 연결/1920x720영상 및 속도/RPM 변화 확인. 좌표/타각 전달은 미검증.
> 이전 GPS START/type14=GNSS요청 해석은 폐기: 보관 MCU 실제 실행에서 내비 AUX음성 제어.
> 4개 새 regression 시험. 강제GPS명령/새IMG 없음. r30 기기 수집 기능 유지.

> **2026-10-09 r30:** [MCU 응답 변환 및 앱 요약 수집](id6-r30-can-response-and-summary.md).
> 보관 MCU 내부 E0/01→DE10/04/00, E0/00→DE10/04/01 실행 시험 확인.
> 설정에서 시작/종료하는 수집에 can-update-summary.txt 추가. 요청/WIRE/RX/승인/거절/손실 집계.
> 관찰만 수행, CAN 진입 명령/승인 조건/MCU/CAN firmware는 변경하지 않음.
> 내부 MCU↔CAN 선로는 앱에서 보이지 않으며 CAN0%/조도 즉시 전환은 미해결.
> codex/id6-r30-release-20261009 / id6-v5-r30. main 변경/자동 flash 없음.
> 최신 IMG 및 검증 수치는 releases/id6-v5-r30/verification.json 참조.

> **2026-10-09 구형 CAN 업데이트 비교:** [5버전 ARM 실행/OTA 서버](can-update-version-comparison-2026-10-09.md).
> 2411/2412/2603/2607/2609 시작wire AA5500054C1004009B 동일, DE10/04/status0 조건 동일.
> DE00/00은 구형도 승인 아님. 새30시험 통과; 시작방식 차이가0% 원인이라는 증거 없음.
> 서버CAN URL은322MB ZIP/485항목/PDF152/firmware0. 전체 다운로드 안 함.
> 관련 대체명404, bucket목록403. 유효한 최신CAN 파일 미확보. 새IMG/기기변경 없음.

> **2026-10-09 CAN 중계 심화:** [MCU/CAN 링크 주소 및 진입 명령](can-mcu-relay-audit-2026-10-09.md).
> 보관 MCU payload 링크0x08004000 / CAN0x08002000. 이전0x08000000 주소 해석 일부 오류.
> 올바른 base로 실제 Thumb 실행: MCU4C10/04/00 → USART3 queue50/01,
> CAN app은0x08001800에A5 진입표시/재시작. 부트로더는 MCE에 없음.
> tests/test_can_mcu_relay.py5시험 통과. 실기 중계/현재 MCU0_00_94는 미확인.
> 역사 mods/patch_canbus.py 생성 차단; 기존 후보 MCE flash 금지. 기존 자료 삭제 없음.
> 새 IMG/기기 변경 없음. CAN0% 및 조도 즉시 전환은 미해결.

> **2026-10-09 CarPlay 위치/발열 조사:** [GPS/방위/전력 조사](carplay-location-power-investigation-2026-10-09.md).
> 사용자: iPhone Air, 무선 CarPlay+무선 충전, 카카오내비/티맵+Spotify. 출발 방향 오판 추가.
> r29 실기 RX109 valid, UART9/9 두 회, DE00/00 일곱 회; DE10/04 승인 없음.
> GPS 시작/종료 요청 코드 발견. 실제 GNSS/heading→아이폰 전달 및 열 개선은 미확인.
> PC 분석기 GPS 요청 횟수 추가, 관련13시험 통과. 새 IMG/기기 패치/릴리즈 없음.
> CarLife heading 문자열을 CarPlay 근거로 사용하지 않는다. 조향각은 절대 방위가 아니다.

> **2026-10-09 r29:** [실기 CAN 시작 응답 조사/clock 보호](id6-r29-can-handshake-and-clock.md).
> r28 실기: 파일 무결성/UART9bytes 송신·재시도 성공, CAN 시작ACK/데이터 전송 없음.
> 주야간8D1/0에 따라SDK38/100 변동 확인. 조도 즉시 전환은 미해결.
> D0 43/5C는 RPM 경로, 조도 아니다. CAN 박스 라벨 확인 불가능하다는 사용자 답변.
> 시각이9시간 뒤로 바뀌는 로그 확보.600초 제한은monotonic/fail-closed로 수정.
> r29는 최종UART프레임 및 DE승인 처리 분기 계측, 무손실/하드웨어 해결 주장 금지.
> Linux mount/full-tree 및 최종2,145파일 검증. IMG20,398,652bytes.
> codex/id6-r29-release-20261009 / id6-v5-r29. main 변경/자동 flash 없음.
> UI3+3/28차종/저장·재부팅/색상 제거/밝기38..100/화면끄기 유지.

> **2026-10-09 r28:** [진단 확대 및 최대 밝기 확인](id6-r28-diagnostics-and-brightness.md).
> 실기 수집 경로는 설정 버튼이다. 2580 실패 보고 유지; 과거 STATUS의2582는 고정 문구.
> RX/TX, UART write 결과, CAN 파일 검사 분기·헤더/길이/체크섬,
> 업데이트 timer/상태, 밝기·야간모드 요청/SDK 변화를 bounded events로 추가 수집.
> 600초, RX/events 각4MiB, 현재/직전 세션만. 앱에 안 오는 원시 차량 CAN은 수집 불가.
> UI60+40=SDK100이므로 상한 유지. 초과 지원 근거 없음. 하드웨어 휘도 실측 아님.
> 371시험/Ubuntu ARM/C mock, Linux kernel/full-tree, 최종2,145파일 해시 검증.
> IMG20,398,652bytes, 제한 대비290,816bytes 여유. 실기 계측 확인은 별도.
> CAN0%/조도 즉시 전환 해결 주장 금지. 원본28차종/저장·재부팅/홈3+3 유지.
> releases/id6-v5-r28/verification.json 및 manifest 확인; raw 로그 GitHub 업로드 금지.
> codex/id6-r28-release-20261009 또는 id6-v5-r28에서 재개. main 변경/자동 flash 없음.

> **2026-10-09 r27:** [차량 저장/재부팅 및 실기 RX 분석](id6-r27-save-reboot-and-log-review.md).
> 차량 선택 아래 저장 및 재부팅 버튼. 저장·fsync 성공 시에만 순정 reboot 요청.
> 재부팅 함수는 mock으로 검증, 실기 확인 별도. 원본 28차종/색상 제거 유지.
> 첫 실제 USB native RX 수령: 24초/정상60프레임. RX/export 동작은 확인됨.
> CAN update ACK와 8D/8B 없음. 업데이트0% 및 라이트/밝기 사건 원인 확정 불가.
> PC 분석기 RX twos-complement checksum 지원. 기기 logging/CAN/밝기 코드는 그대로.
> raw device logs는 로컬 ignored build/device-logs/에만. 식별정보 GH 업로드 금지.
> 검증은 releases/id6-v5-r27/verification.json과 최종 manifest 확인.
> codex/id6-r27-release-20261009 또는 id6-v5-r27에서 재개. main 변경 없음.

> **2026-10-09 r26:** [색상 합성 제거 / 원본 차량 그림](id6-r26-oem-only.md).
> 사용자 요청으로 색상 기능 폐기. r25 및 후속 review 결과 모두 승인되지 않음.
> 28차종 선택/저장 유지. 팔레트·색상 설정·native 합성·mask/color FTU 제거.
> 기존 색상값은 무시하고 선택한 모델의 원본 ID6 그림만 표시. 공장 초기화 불필요.
> 로그 중단 유지. 화면 끄기/조도 해결 주장 금지. 실기 적용 확인 별도.
> releases/id6-v5-r26/verification.json과 최종 manifest 확인.
> codex/id6-r26-release-20261009 또는 id6-v5-r26 태그에서 재개. main 변경 없음.

> **2026-10-09 r25:** [중복 색상 설정 제거 / 도장 명암 조정](id6-r25-paint.md).
> r24 사용자 피드백: 화이트가 실버처럼 보이고 별도 색상 설정 항목 불필요.
> 차량 아이콘 선택의 목록 아래 팔레트 하나만 유지. 저장/28차종 지원 유지.
> 화이트 전용 명암 곡선과 중성 clearcoat 반사 적용. 2D 근사색, OEM 3D 재질 아님.
> 검증 수치는 releases/id6-v5-r25/verification.json과 최종 manifest 확인.
> codex/id6-r25-release-20261009 또는 id6-v5-r25 태그에서 재개.
> 기기 색상 승인은 별도. 로그 중단 유지, 화면 끄기/조도 해결 주장 금지.

> **2026-10-09 r24:** [차량 목록 아래 팔레트/28차종 합성](id6-r24-inline-palette.md).
> r23에서 팔레트 메뉴 실기 표시 실패. 사용자 사진에도 목록만 보인다.
> 기존 BBgWindow 안에 목록/팔레트/안내를 함께 배치, 탭 제거, 흰색 colorTab 명시.
> 28차종 모델별 차체 mask를 사용해 앱 C 코드로 합성. 공통 원본+9색, 다음 앱 시작/재부팅 적용.
> 근사 2D 마스크/화면용 색이며 OEM 3D 도장 렌더러가 아니다. SUV 유리 경계 추가 보정.
> 266 관련 pytest, native 280 조합 저장 검사, 236개 실제 C 합성 결과 픽셀 검사.
> 기기 팔레트 표시/터치/합성은 여전히 실기 확인 필요. r22 차량 변경 성공 피드백 유지.
> 로그 개발 중단, 화면 끄기/조도 해결 주장 금지. main 변경 없음.
> releases/id6-v5-r24/verification.json 및 릴리즈 manifest 확인.
> codex/id6-r24-release-20261009 또는 id6-v5-r24 태그에서 계속.

> **2026-10-09 r23 색상 합성 시험판:** [기능/출처/범위](id6-r23-runtime-color.md).
> 사용자가 r22 차량 변경 성공을 확인했다. 저장/해상도별 선택 수정 유지.
> F20만 앱 내부 C 합성 지원: 원본 + BMW 색상 9종, 도장색은 화면용 근사값.
> 설정의 차량 선택 → 색상 탭. 저장 후 다음 앱 시작/재부팅 때 적용. 다른 27종 원본 유지.
> 색상별 그림을 IMG에 추가하지 않고 /tmp의 정상/선택 PNG 두 장으로 처리한다.
> r23 색상 실기 검증은 별도. 로그 개발 중단, 깨우기/조도 해결 주장 금지.
> 검증 수치는 releases/id6-v5-r23/verification.json 및 manifest 확인.
> codex/id6-r23-release-20261009 또는 id6-v5-r23 태그에서 계속. main 변경 없음.

> **2026-10-09 r22:** [내부 저장/전체 해상도 적용/회색 유지](id6-r22-release.md).
> 차량 선택값은 /data/id6-vehicle.txt. 15개 해상도별 getter도 모델별 FTU 선택에 연결.
> r22 설치 후 차종을 다시 선택해야 함. 색상 기능은 용량/복잡도 때문에 회색으로 유지.
> 사용자 요청으로 로그 추가 개발 중단. 로그/깨우기/차량 선택의 실기 성공을 주장하지 않음.
> 빌드 검증은 r22 manifest/verification.json 확인. main은 변경하지 않는다.
> IMG 20,533,820 bytes, 재추출 2,145파일 hash 일치, 관련 pytest 195 passed 및 native harness 성공.
> 다른 PC는 codex/id6-r22-release-20261009 또는 id6-v5-r22 태그에서 이어간다.

> **r21 실기 실패 보고 / 미배포 수정:** [차량 선택 후속 조사](id6-r21-device-feedback.md).
> 재부팅해도 차량 그림 그대로, 로그도 실패. 사용자는 로깅 추가 개발 중단 요청.
> 로컬 소스는 차량 설정을 /data에 저장하고 15개 해상도별 getter 누락을 수정했다.
> 신규 ARM 30개와 Ubuntu persistence harness 통과. 이 수정은 기존 r21 IMG에 포함되지 않음.
> 아래 미배포 상태는 역사 기록. 후속 r22에서 반영. 흰색 원본 홈 Hero 미발견.

> **2026-10-09 r21:** [카드 크기/차량 이동/설정 통합](id6-r21-release.md).
> 카드 495×570, 간격 60px. 화살표는 바깥 여백 중앙. r20 고정 차량 overlay 폐기.
> 차량을 slide item 전체 그림에 합성, 28개 모델별 main FTU 선택. 저장 후 다음 앱 시작 시 적용.
> 차량 선택/진단 로그 시작/종료·내보내기는 OTA·공장 초기화와 같은 시스템 페이지에 통합.
> IMG 20,533,820 bytes, 재추출 2,145파일 hash 일치, pytest 167 passed 및 native harness 성공.
> 빌드/검증 결과는 r21 릴리즈 manifest와 verification.json 확인. 실기 성공은 아직 미확인.
> `codex/id6-r21-release-20261009` 또는 r21 태그로 이어간다. 아래 r20 기록은 역사 기록.

> **2026-10-09 r20:** [축소 홈/원본 배경/28종 선택](id6-r20-release.md).
> 카드 432×480, 간격 60px 유지. 홈 크기 가로·세로 각각 80%. OEM 배경 텍스처 사용.
> 차량은 배경 underlay 대신 카드 위 전용 picture control. 원본 F바디 25종+G바디 3종.
> 관련 테스트 168 passed, native C harness 성공. 실기 표시/로그/깨우기 성공은 미확인.
> 설치 IMG와 검증 결과는 `releases/id6-v5-r20/verification.json` 및 r20 prerelease 확인.
> `codex/id6-r20-release-20261009` 또는 r20 태그로 이어간다. 아래 r19 기록은 이전 버전.

> **2026-10-09 r19 최신 요청:** [3+3 홈/차량 선택/네이티브 진단 후보](id6-r19-device-candidate.md).
> 스포츠·사운드·화면 스타일 홈 메뉴 숨김, 화면 끄기 카드 추가. 설정에서 6차종 그림 선택.
> 최신 홈: 550×600 카드 3개, 상하 여백 60px, 카드 간격 60px. 원본 좌우 화살표 공간 확보.
> Ubuntu 새 ARM helper/native C harness 성공, 관련 회귀 111 passed. 실차 성공은 아직 미확인.
> `tools/build_id6_r19_vm.py`가 Ubuntu 컴파일→Linux kernel/full diff→wrap→전체 hash 검증을 수행.
> `build/id6-r19-ui-draft/gallery.html`은 디자인 초안이며 설치용이 아니다. 실차 해결 주장 금지.
> 추가 요청 반영: 원본 ID6 좌우 페이지 화살표, 터치/선택 동기화.
> Linux kernel mount/full-tree diff 및 최종 IMG 재추출/전체 SHA256 검증 성공.
> `releases/id6-v5-r19/verification.json`과 GitHub `id6-v5-r19` prerelease의 IMG/미리보기/verified-tree ZIP을 사용.
> 다른 PC에서는 `codex/id6-r19-release-20261009` 또는 릴리즈 태그를 체크아웃. main은 변경하지 않음.
> 로그/즉시 깨우기/조도 전환의 실차 해결을 주장하지 않는다. 아래 r14/r18/초안 내용은 역사 기록.

> **최신 UI 후보: ID6 원본 기반 홈 3+3+2.** [r18 검토 범위](id6-r18-three-home.md).
> `build/id6-r18-three/gallery.html`. ID7 중단, 원본 PNG 최대 활용, 기능 경로 유지.
> native iDrive 3페이지 선택 어댑터 포함. IMG/모션 동일성/실차 해결 검증은 미완료.

> **2026-10-09 최종 확인: ID6로 재변경, 홈은 페이지당 3개 메뉴.**
> 사용자가 ID7 중단 및 ID6 진행을 확인했다. 아래 ID7 전환 메모는 역사 기록이다.
> 원본 그림을 먼저 제시하고, 홈·하위 화면 전체를 ID6 기준으로 구성한다.
> 기존 앱 기능 유지. NBT의 content-preview 그림을 홈 Hero와 같다고 주장하지 않는다.

> **2026-10-09 최신 방향: ID7풍으로 변경.** [새 작업 기준](id7-direction.md).
> ID6 r17 후보는 보존하지만 승인·배포하지 않는다. 지금까지 추출한 NBT 자료를
> ID7 원본으로 간주하지 않는다. ID7 리소스 식별 → 원본 제시 → 홈/하위 화면 시안 순서.
> 기존 기능 유지. 모션 동일성, 로그/깨우기/조도 해결, 새 IMG는 아직 미확인이다.

> **2026-10-09 r17 OEM UI 포팅 검토 후보:** [출처·범위·남은 작업](id6-r17-psdz-port.md).
> `build/id6-r17-psdz-port-final/gallery.html`. 134 FTU의 기능 메타데이터를 보존하며
> 스킨 적용. OEM PNG/생성본 두 종류 구분. 3D 장면·일부 제어 리소스는 미완료.
> 새 IMG 아님. 로그/깨우기/조도 해결을 주장하지 않는다.

> **2026-10-09 PSdZData Full 확보:** [로컬 선택 추출](psdzdata-local-extraction.md).
> `D:/Downloads/v4.60.42_PSdZData.7z`에서 2719/2720의 BIN/XML 네 파일 선택 추출 완료.
> 한 솔리드 블록으로 순차 해제가 필요. 입력 원본 보존. 홈 원본 확보/교체 완료는 아직 아님.

> **2026-10-08 홈 원본 요청이 우선:** r16의 커뮤니티 홈 그림 복귀는 사용자에게 거절됨.
> [ID6 원본 재검색 결과](id6-original-source-audit.md)를 먼저 읽는다.
> BMW 원본 덤프는 현재 접근 제한. 공개 J29 자료에는 BMW Main/Heroes가 없음.
> 커뮤니티/생성 이미지 대체 금지. r16 생성기를 중단시켰으며 기존 미리보기는 폐기 후보임.
> 홈 전체 원본 교체는 미완료. 접근 제한 우회나 사용자 승인 없는 저자 연락 금지.

> **2026-10-08 r16 검토 후보:** [원본 자료 범위 / 네이티브 수정 / 남은 작업](id6-r16-review.md).
> `build/id6-r16-review-final/gallery.html`. 실제 J29 ID6 자료와 커뮤니티 그림을 구분한다.
> 로그/깨우기는 네이티브 수정 후보 + 모의 테스트만 완료. 실차 해결 확인·IMG 생성은 미완료.
> 차종 그림 선택으로 테마 기능 대체 요청은 기록했으나 선택/저장 동작은 아직 미구현.

> **2026-10-08 실차 실패 보고가 우선:** [실차 결과 / 추가 데이터 조사](device-feedback-2026-10-08.md).
> 2580/2582 후 USB 폴더 자체가 없음. 화면 끄기 후 터치하면 부팅 로고부터 재시작.
> 로그와 즉시 깨우기는 정상 작동이 아니며 원인은 아직 미확정.
> 새 소스는 4+4 및 원색 RGBA 카드 UI 후보. 설치용 새 IMG가 아니다.
> 외기온도는 앱 경로 있음; 냉각수/오일/개별 공기압/순정 라디오 표시·조작은 미확인.

> **최신 r14:** [순환 로그 / 다른 PC 인수인계](id6-r14-release.md).
> `releases/id6-v5-r14/`의 IMG·manifest·미리보기·빌드 로그가 최신 배포 기준.
> 2580 시작 / 2582 종료·내보내기 / 10분·4MiB 종료 유지.
> USB 8회분·128MiB 기준 오래된 완료 ID6 로그만 순환 삭제. 관련 없는 파일 보호.
> r13 UI·화면 끄기·밝기 유지. 실차 CAN/조도 문제는 여전히 미해결.

> **최신 r13:** [id6-r13-bounded.md](id6-r13-bounded.md).
> 2580 새 수집 / 2582 종료 후 내보내기 / 10분·약4MiB 자동 종료.
> 이전 세션 타이머 격리, 동일 세션 USB 폴더 재사용, 최대 8폴더(삭제 없이 거부).
> UI·화면 끄기·최저밝기는 r12 유지. `build/id6-v5-r13-final-tree` 참조.
> Ubuntu 빌드 결과와 실제 크기는 r13 문서를 확인. 실차 검증은 별도.

> **최신 r12 / Ubuntu 준비:** [id6-r12-ready.md](id6-r12-ready.md).
> 게이지와 바늘만 28px 아래 이동, 중앙 숫자/단위 유지. 모든 r11 변경 포함.
> `build/id6-v5-r12-ready-tree`, `build/id6-v5-r12-ready/gallery.html`.
> `C:/Shared/id6-v5-r12-ready/build_id6_v5_user.sh`가 Linux 빌드→커널 비교→
> wrap→최종 재추출 해시검증과 크기 제한까지 실행. Linux 최종 크기/실차는 미확인.

> **최신 UI r11:** 스포츠 디스플레이는 두 게이지만 남김.
> 연료·안전벨트·P·온도 등 기존 하단 표시 및 ‘속도/엔진 회전수’ 설명 문구 제거.
> 단위와 수신 경로 유지. 위젯 ID는 보존하고 하단 위젯은 숨김+화면 밖 배치.
> `build/id6-v5-r11-minimal-tree`, `build/id6-v5-r11-minimal/gallery.html`.
> r10 하위 화면 배경 정리 포함. Linux 패키징/실차 확인은 미완료.

> **최신 UI r10:** [id6-r10-open-surfaces.md](id6-r10-open-surfaces.md).
> 하위 화면의 회색 장식 패널을 제거하고 밝기 페이지 배경으로 통일.
> `build/id6-v5-r10-open-tree`, `build/id6-v5-r10-open/gallery.html` 참조.
> r9 기능 변경 유지. Ubuntu 패키징과 실차 검증은 아직 미완료.

> **최신 r9 검증 후보:** [id6-r9-delivery.md](id6-r9-delivery.md)를 먼저 읽는다.
> 속도/RPM 계기판은 수신·초기 진입 경로에 연결했다. UI와 15초 복귀 삭제를 새 트리에 포함.
> `build/id6-v5-r9-release-tree`, `build/id6-v5-r9-release/gallery.html` 참조.
> 아래 "연결 미완료"는 역사 상태. Ubuntu 패키징과 실차 검증은 여전히 미완료다.

> **2026-09-28 최신 요청:** 스포츠 디스플레이의 마력/토크 계획을 폐기하고,
> 왼쪽 속도 0–260 km/h, 오른쪽 RPM 0–6 (×1000 rpm)으로 변경한다.
> 기존 속도/RPM 위젯의 수신 경로를 재사용해야 하며, 새 눈금/바늘 연결은 아직 미완료.
> 동영상 프레임을 왼쪽으로 향하게 수정한 새 리소스는
> `assets/id6-r9/connections-atlas-video-left.png`. 재생 삼각형은 오른쪽 유지.
> 시점 수정은 완료했으나 빌드 반영은 아직 미완료. 나머지 4개는 원본 atlas 사용.
> 화면 끄기 15초 자동 복귀는 사용자 요청으로 소스에서 제거했다. 터치 깨우기는 유지.
> `tests/test_runtime_v5.py` 110개 통과. 이전 r8 트리/배포물에는 아직 반영되지 않았다.
> 아래 15초 복귀 및 마력/토크 관련 문구는 과거 상태다. UI 마무리와 새 빌드는 미완료.

> **최신 r8-final:** 설정 목록 x=60(1920 기준), 내용 패널 100px 왼쪽 이동.
> Android Auto/CarPlay/Miracast/AirPlay/동영상 카드 심벌 구분, 메뉴의 뒤로 카드는 유지.
> Bluetooth 32개 layout은 원본 위치/위젯/상태/동작 유지 + 외형만 변경.
> `build/id6-v5-r8-final-tree`, `build/id6-v5-r8-final`이 최신 후보다. 세부 상태는 v5 문서.

> **최신 UI r7-restored:** 사용자가 첨부한 v4 홈으로 복구(전원 장식 없음).
> 하위 화면 좌측 장식 레일 제거, 모든 해상도의 BackButton 93개를 숨김/터치 불가 처리.
> 홈 버튼/물리 키/메뉴 라우팅은 유지. `build/id6-v5-r7-restored` 미리보기 참조.
> r6-community보다 이 요청이 우선한다. 실차/Ubuntu 검증은 아직 미완료다.

> **UI 최신 r6-community:** `docs/id6-v5-status.md` 상단 및
> `references/id6-user-20260927/README.md`를 읽을 것. 홈 내부 그림은 커뮤니티 원본.
> 스포츠 디스플레이는 데이터 미연결 디자인 시안이며 실제 계기판 교체는 미완료.

> **현재 작업:** [id6-v5-status.md](id6-v5-status.md). 실차에서 화면 끄기와
> 2580→2582 USB 내보내기도 실패했다는 보고를 반영한 새 검증 후보다.
> v5의 화면 꺼짐은 첫 시험 안전장치로 15초 후 자동 복귀한다. Linux 패키징 미완료.

> **UI 제1원칙 추가:** [id6-design-rules.md](id6-design-rules.md)를 준수할 것.
> 실제 ID6 아이콘/하위 메뉴와의 충실도가 우선이다. v5 생성 아이콘 시안은
> 적용 금지 상태이며, 완성 또는 승인된 테마로 취급하지 않는다.

> **2026-09-27 우선 업데이트:** [id6-v4-status.md](id6-v4-status.md)를 먼저 함께 읽을 것.
> 기존 대형 v3는 파티션 제한으로 설치 불가, compact는 설치 성공 후 Bluetooth 불능을
> 사용자가 보고했다. 아래의 "실차 설치 미보고", "4열"은 역사 기록이다.
> 새 요청은 OTA Bluetooth UI 복원 + 한글 홈 5열. v4는 아직 후보이며 실차 검증 전이다.
> 23,851,580-byte v3를 다시 설치하도록 권하지 않는다.

## 0. 현재 상태를 먼저 이해할 것

- 저장소: 비공개 `HyosanL/carplay`, 작업 브랜치 `codex/canbus-update-investigation`.
  `main`은 예전 상태이며 이 작업을 main에 머지하지 않았다.
- 최우선 목표: BMW F20에서 전조등 OFF 지연과 무관하게 **외부 조도로 즉시 주야간 전환**.
  **미해결**. v3는 조도 해결 펌웨어가 아니라 UI + 화면 끄기 + 진단 앱 이미지다.
- 사용자: 한국어. 10.25인치 화면, F20 1시리즈 후기형(LCI), ID6 스타일 승인.
  홈은 4열×2페이지, My BMW는 승인된 F20 LCI 차량 그림. 하위 화면도 유지한다.
- 마지막 전달: v3 IMG 및 미리보기. 사용자가 v3를 차량에 설치했다는 보고는 아직 없다.
  실제 장치의 RX 로그도 아직 받지 않았다. PC/VM 검증과 실차 성공을 혼동하지 않는다.
- 소스·이미지·기록을 새 PC에서 바로 이어갈 수 있게 GitHub 업로드를 요청받았다.
  다음 실제 작업은 **실차 로그 수령/분석**이며, 더 예쁜 UI를 만드는 일이 최우선이 아니다.

## 1. 새 PC 시작

GitHub의 해당 브랜치를 체크아웃한다. main만 받으면 현재 파일들이 보이지 않는다.
GitHub 관련 작업은 사용자의 전역 지침대로 커넥터를 우선하며, 로컬 Git 전송이
필요한 예외에는 이유를 먼저 설명한다. 저장소 공개 전환·main 머지·강제 push는 요청받지 않았다.

Python 3.12 이상, 저장소 루트에서:

```sh
python -m pip install -e ".[dev]" -r requirements-dev.txt
python -m tools.bootstrap_workspace
python -m pytest -q -m "not slow"
```

Windows에서는 `python` 대신 `py -3.12`를 사용할 수 있다.
bootstrap은 추적된 원본 IMG를 아래 무시된 캐시 폴더로 복원한다. 기존 폴더는 덮어쓰지 않는다.

| 원본 (Git에 포함) | 복원 위치 |
|---|---|
| `references/Original Version 260309.img` | `references/ext_orig` |
| `references/User Configurated Version(UI).img` | `references/ext_ui` |
| `references/firmwares/update2607latestOTA.img` | `build/base_ota` |
| `assets/legacy-car-info/home_icon_carinfo_{n,s}.png` | `build/tree/ui/HomePage` |

이전에는 마지막 차량 타일이 `build/`에만 있어 새 clone에서 빌드가 실패할 수 있었다.
이번 인수인계에 원본 타일과 bootstrap을 포함했다. v3 UI는 이후 승인된 ID6 그림으로 대체한다.
`build/` 전체, VM 디스크, C:\Shared 자체는 업로드하지 않았다. 새 PC에서 Ubuntu는 별도 준비한다.

## 2. 바로 사용할 수 있는 산출물

`releases/id6-v3/`:

- `UI-OTA-ID6-F20-LCI-v3.img`: 23,851,580 bytes.
  SHA-256 `2bede252726da84f114f8485e75b09137a293f36b281e7e18bc38b8fd86966dd`.
- `ID6-v3-PREVIEWS.zip`: 실제 FTU/PNG 리소스의 정적 미리보기. 실기 스크린샷 아님.
- `manifest.json`: 앱 기준 버전과 트리 내 1,116개 파일의 SHA-256.
- `ubuntu-build.log`: 수정 후 셸 테스트 4개 통과와 실제 mksquashfs/커널 마운트 전체 비교 증거.

기준 앱 `T113-01-02-20260910-01`, 보관 OTA를 사용했다.
`latestOTA`는 로컬 파일명이지 향후에도 최신이라는 보증은 아니다.
community 메뉴 라우팅 + F20 ID6 UI + 700ms 화면 끄기 + RX logger + 개선된 2580/2582 포함.
**CAN 펌웨어/버전 우회/조도 임계값 변경은 포함하지 않는다.**

검증: 전체 Windows 테스트 208 passed / 6 skipped / 10 deselected.
공백 USB 경로 수정 후 관련 ARM/레이아웃 13개 재통과, Ubuntu 셸 4개 통과.
Linux xz 128KiB SquashFS read-only 커널 마운트/full diff 통과.
최종 IMG를 다시 풀어 manifest의 1,116개 파일 SHA-256/개수 일치 확인.
기존 Windows 셸 테스트 2개와 slow 10개는 이 기록에서 실행됐다고 주장하지 않는다.

GitHub 인수인계 준비 후, 기존 캐시가 없는 별도 detached checkout에서 bootstrap과
v3 빌드를 다시 실행했다. 생성된 1,116개 파일 전부가 배포 manifest와 SHA-256 일치했다.
이는 같은 Windows/폰트 환경의 clean-checkout 재현 검증이며, 다른 OS의 픽셀 동일성을 보장하지 않는다.

## 3. 전조등 연동 해결 계획 (우선순위)

### A. 먼저 앱만으로 해결할 수 있는지 판정

사용자에게 주차 상태에서 다음 데이터를 요청한다. 차량에서 테스트 중 주행하지 않는다.

1. 현재 App/MCU/CAN 버전 사진과 v3 설치 여부.
2. `2580`으로 수집 시작 → 센서를 가렸다가 밝히기/전조등 ON-OFF 증상 재현 → `2582` 내보내기.
   실제 조도를 바꾼 시각, 전조등 상태 변화 시각, 화면 전환 시각을 함께 메모한다.
3. USB `ID6-DIAG-날짜-시각-PID/`의 `t113_diag.txt`, `t113.log`,
   `logcat-snapshot.log`, `id6-log.status`, 가능하면 `so.log`를 받는다.
   `EXPORT-COMPLETE.txt`는 복사 완료 표시일 뿐 유효한 CAN 로그 보증이 아니다.
4. 수집 로그에 개인정보/기기명이 있을 수 있다. 기본 저장은 무시된 `build/device-logs/`,
   사용자 동의/비식별화 없이 GitHub에 올리지 않는다.

```sh
python -m mods.canbus_diagnostics log build/device-logs/t113.log
python -m mods.canbus_diagnostics log build/device-logs/logcat-snapshot.log
```

분석기는 CAN accepted/refused/raw status, version text, `daynight_events`, 프레임 종류 개수를 낸다.
시각 상관관계는 원본 로그와 사용자 메모도 함께 본다. 유효 프레임 0개는 무응답 확정이 아니다.
두 로그는 중복될 수 있으므로 무조건 이어붙여 이벤트 개수를 합산하지 않는다.

- 앱에 독립된 조도값이 오거나 IIO 밝기 센서가 실제 존재한다면:
  읽기 전용 값 관측으로 밝기/전조등과의 상관관계 확인 → 앱의 주야간 판단을 해당 값으로 전환.
  실측 기반 최소 히스테리시스만 사용하고 긴 지연을 다시 넣지 않는다.
  센서 누락/이상 때 기존 동작으로 복귀, 수동 밝기 설정 유지, 앱 테마와 패널 백라이트 양쪽 검증.
- 앱에 전조등 기반 0/1만 늦게 도착한다면:
  앱이 아직 받지 못한 외부 밝기를 추측해 즉시 전환할 수 없다.
  시간대 기반 전환/강제 주간은 대안일 뿐 조도 기반 목표 달성이 아니다.
  조도 원본이 어디서 차단되는지 MCU/CAN 브리지 경로를 조사한다.

현재 OTA 근거: `0x22a298` type 0x8D 분기, `0x22a8c8` 이후 값 0/1 판정,
`0x22a8f4`에서 `lk::set_link_night_mode(bool)` 호출. 독립 조도값은 아직 확인되지 않았다.
진단은 IIO `in_illuminance*`, 입력 장치 이름, 백라이트 속성을 수집한다.
이 조사만으로 센서가 반드시 있다/없다를 확정하지 않는다.
과거 분석에는 별도 물리 dim 경로 가능성도 있으므로 CarPlay 테마만 바뀌는지와 패널 밝기를 구분한다.

### B. 앱 경로가 없으면 CAN 업데이트 0%부터 정확히 진단

- 판매자 확인 원본도 0%였다. 당시 CAN 표시 `can-bm-00-bm113-hd44`는 실패 시도 전부터 존재.
- 원본 MCE는 `references/old version 20241107BM113.zip` 내부
  `20241107BM113/can_tk668_bmw.mce` (78,624 B).
  SHA-256 `00b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e`.
- 앱에 파일을 정확한 이름으로 놓아야 한다. `_0x32E`를 붙인 이름은 과거 탐색 실패 원인 중 하나다.
- OTA 로컬 파일 선택→읽기→시작 요청 경로에 현재/파일 버전 비교 차단은 발견하지 못했다.
  수신 `DE / 10 04 STATUS`의 status=0만 계속하고 nonzero는 조용히 반환한다.
  OTA `0x26b658`/`0x26b660`, 구 2603 `0x232300`/`0x232308`을 혼동하지 않는다.
- nonzero가 실제로 오면 raw 값/버전/보드와 판매자 설명을 대조해 의미부터 확인한다.
  ACK 자체가 없으면 로그 활성 여부, 파일 탐색, 시작 요청, MCU→CAN 전달을 구분한다.
- 오류를 성공으로 바꾸는 것, 날짜/보드 ID 변조는 버전 비교 제거가 아니다. 무작정 우회 금지.
  필요 시 실행 중 hd44에 맞는 펌웨어/프로토콜/복구 방법을 판매자에게 확인한다.

### C. 조도 CAN 패치는 검증 후에만

`mods/patch_canbus.py`의 0x32E byte0, <=2 night / >=4 day / 3 hold는 **실차 의미 미검증**.
현재 버전에 바로 넣거나 예전 MCE를 무작정 강제 설치하지 않는다.
업스트림 CAN 캡처가 필요할 수 있다. 앱의 UART 로그가 raw CAN 프레임을 모두 담는다는 보장은 없다.
실제 F20 LCI의 조도 필드·스케일·프레임 갱신·보드 호환성을 확인한 뒤 에뮬레이터 테스트,
복구 가능한 별도 실험본, 주차 상태 검증 순서로 진행한다. 하드웨어 연결은 사용자와 별도 협의한다.

## 4. 재빌드 (원래 PC 경로/VM에 종속되지 않는 절차)

bootstrap 이후 저장소 루트:

```sh
python -m mods.id6_v3 build/id6-new-tree build/id6-new-preview
```

출력 폴더는 존재하지 않는 새 이름이어야 한다. 폰트는 Windows Segoe UI / Linux DejaVuSans
차이로 생성 PNG/manifest가 달라질 수 있다. 정확한 배포본이 필요하면 releases의 IMG를 사용한다.

Ubuntu에서 Python 3.12+, `squashfs-tools`, `fonts-dejavu-core`와 sudo가 필요하다.
Ubuntu를 패키징 전용으로 쓰는 경우는 Python 표준 라이브러리 셸 테스트만 실행하므로
Python 3.10도 가능하다. 새 PC의 공유 경로는 자동으로 존재하지 않는다.

Ubuntu에서 repo를 직접 열거나 build tree를 공유한 뒤:

```sh
python3 -m unittest discover -s tests -p test_diagnostics_v3.py -v
sudo bash tools/build_canbus_diag_vm.sh build/id6-new-tree build/id6-new.sqfs
python -m zkfw wrap build/id6-new.sqfs build/UI-ID6-new.img
python -m zkfw unpack build/UI-ID6-new.img build/id6-new-verify
python -m tools.verify_release_tree build/id6-new-verify build/id6-new-preview/manifest.json
```

Python 환경은 sudo 아래가 아니라 일반 사용자 환경에서 실행한다. 포장/검증은 Windows로
돌아와 실행해도 된다. `tools/build_id6_v3_user.sh`는 원래 PC의 C:\Shared 배치용 래퍼이며
새 PC에서 그 파일 하나만 실행하면 모든 준비가 되는 것은 아니다. 위 상대경로 절차가 표준이다.
`zkfw pack`은 실험용 Python writer: 과거 커널 마운트 실패. 배포에 사용하지 않는다.
압축 시각 때문에 재빌드 IMG 전체 해시는 달라질 수 있다. 해당 빌드 manifest로 검증한다.

## 5. 주요 코드와 주의할 이력

- `mods/id6_v3.py`: 현재 빌드 진입점. v2 테마 + details + v3 진단 명령 + RX 로깅.
- `mods/id6_approved.py`, `mods/id6_details.py`: 승인된 그림과 FTU 배치/선택 리소스.
- `assets/id6-approved/`: 승인본·제작 atlas·프롬프트. 새로 그림을 만들 필요 없다.
- `mods/patch_screenoff.py`: ARM 후킹/타이머. v3는 `diagnostic_commands` 인자를 준다.
  기본 diag 경로는 구 USB run.sh 실행 기능이 남아 있으므로 v3 빌더를 사용한다.
- 화면 끄기: 홈의 x<160,y<100 영역 전체, 700ms. 좌상단 전원 그림은 그 영역 표시다.
  하위 화면 좌상단은 홈 이동. 백라이트 off이며 시스템 전원 종료 아님.
- `mods/diagnostics_v3.py`: 2580 캡처 최대8MiB, 2582 USB 폴더 내보내기. run.sh 실행 안 함.
  `/proc/mounts`의 공백 escape 보존은 반드시 `read -r` 사용.
  초기 `read`는 USB040space로 오해해 테스트 2개 실패했고 수정 후 Ubuntu 4개 통과했다.
- `mods/canbus_diagnostics.py`: 기존 RX logger 분기 1바이트 수정, MCE 검사, 로그 분석.
- `emu/`, `tests/test_id6_v3.py`, `tests/test_screenoff_patch.py`: 실제 ARM 바이트 검증.
- `docs/daynight-findings.md`: 상반되는 초기 가설이 섞인 역사 문서.
  "0x202 처리 없음"은 뒤에서 번복됐으며, "버전 날짜만 바꾸면 된다"도 확정 사실이 아니다.
- `docs/next-steps.md`/구 배포 문서보다 이 handoff와 v3 상태/재조사 문서를 우선한다.

## 6. 다음 Codex에게 전달할 프롬프트

> AGENTS.md와 docs/HANDOFF.md부터 읽고 이어서 진행해.
> 전조등 연동 지연은 아직 미해결이고, v3는 진단용이다.
> UI와 화면 끄기를 보존하면서 실차 로그로 앱만으로 조도값을 사용할 수 있는지 먼저 판정해.
> 없다면 CAN 업데이트 0%의 실제 응답을 분석하고, 근거 없이 버전/거절 ACK를 우회하지 마.
> 실기 성공과 PC/VM 테스트를 구분해서 보고해.
