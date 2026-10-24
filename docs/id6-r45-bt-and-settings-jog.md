# r45 — BT 실행 권한 복구 + 시스템 설정 조그 이동

## 이번 실차 피드백과 원인

r43 BT 실패 ZIP: worker2회 모두 /dev/BT_serial 준비 실패, FD=-1, 실제 write·IS/ST0회.
스위치 콜백과 수동 재시도는 실행됐다. [r44 권한 조사](id6-r44-executable-permissions.md)에서
정상r31/r36 대비 r41/r43의 bin/blink·bin/lylinkapp 실행 비트가 없음을 실제 IMG inode로 확인했다.
Linux에서는0664의 직접 실행이 EACCES로 거부된다. 기존 내용 SHA 검증만으로 놓친 패키징 결함이다.
설치 기기의 stat/서비스 stderr 및 복구는 아직 없으므로 이를 실차 ON 성공으로 표현하지 않는다.

추가 UI 피드백: 좌측 탭/우측 설정 전환이 불완전하고 우측 항목이 일부까지만 이동한다.
원본 settingsActivity의 시스템 우측 회전은 index0..4(5개)로 제한된다.
현재 화면은11개 버튼이며 새 차량/로그뿐 아니라 OTA/화면크기/재취득도 원래5개 밖이다.

## 수정

### BT와 패키징

- r44 로컬 검증본의 **root:root0770** 복구를 통합. tar/Windows 모드에 의존하지 않는다.
- 실제 Linux staging을 정규화하고, 커널 마운트 후 루트 포함2,202inode의 mode/uid/gid와
  두 데몬 실행 가능 여부를 검사한다. 최종 감싼 IMG에서도 독립 inode audit 수행.
- inode 메타데이터 캐시도 payload 객체를 유지/확인하여 Python id 재사용 시 다른 IMG의
  권한 테이블을 잘못 재사용할 가능성을 차단했다. 이는 PC 검증 도구 수정이며 앱 코드가 아니다.
- r42 iAP/기존 속도·실험 yaw·BT daemon/페어링·MCU/CAN 파일은 그대로 유지한다.

### 설정 조그

- 현재1920×720 기기의 기본 settingsActivity에서 시스템 선택을 다음11개 실제 버튼으로 연결한다:
  MCU → 순정화면 → CAN → 공장설정 → 재부팅 → OTA → 화면크기 → 재취득 → 차량선택 → 로그시작 → 로그내보내기.
- 회전은 포커스만 이동한다. 중앙 누름에서만 선택 버튼을 찾아 **기존 settingsActivity::onClick**을 호출한다.
  기존 기능/확인 절차를 유지하며, 회전만으로 업데이트/초기화/재부팅을 실행하지 않는다.
- 숨겨진 버튼은 건너뛴다. 첫 항목/끝 항목에서는 범위를 넘지 않는다.
- 중앙 누름으로 시스템 우측 진입 시 첫 항목부터 시작하고 오래된 편집 상태를 지운다.
  원래 뒤로 키로 좌측 복귀. 좌측 목록 터치 및 설정 onResume 시 우측/편집 상태와 표시를 정리한다.
- 밝기/사운드/언어/날짜/후방카메라의 기존 우측 편집 기능과 조그 키 해석은 바꾸지 않는다.
  새 물리 좌/우 틸트 키를 추측해 추가한 수정이 아니다.
- 6개 settings FTU의 실제 버튼과 같은 부모 아래 noninteractive 투명 테두리 컨트롤800054를 추가한다.
  각 버튼의 실제 위치를 사용하여 좌표를 맞춘다. 기존 버튼 ID/텍스트/콜백은 보존한다.
  별도 해상도 전용 Activity 클래스의 원본 키 처리까지 모두 교체한 것은 아니다.

## 검증

- 회귀 **1,528 passed / skipped0**.
- 새 ARM20시험: 5개 입력 분기의 처리/원래 명령 재실행 fallback, 레지스터/스택/flags/FPSCR,
  기존 버튼 콜백 사용, 좌측 목록 터치 및 onResume의 상태 정리. libc/SDK는 fixture다.
- Ubuntu C: 전체11항목 왕복·양끝·숨김 건너뛰기·각 ID선택·기존 표시 정리,
  홈UI/루트 포커스/BT 부팅 계측/진단·깨우기 포함 **5개 harness** 통과.
- Linux xz/128KiB mksquashfs, 읽기전용 kernel full-tree diff,2,202inode 권한/소유권,
  최종 IMG 재추출2,153파일 전체 SHA 검증.
- r43 대비 **GUI/native helper＋settings FTU6개 =8개 파일 내용만 변경**.
  기존 홈·하위 카드·폰 연결 라이브러리 등2,145파일 내용은 같다. inode 모드는 정상판0770으로 복구.
- 첫/OTA/마지막 로그 항목의 정적 실제 리소스 미리보기 확인. 실제 장치 화면/조그 입력 시험과 구분한다.

## 설치와 확인

`build/id6-r45-20261024-191154-c303e7/UI-ID6-r45.img`

20,415,036bytes / 제한20,689,468bytes / 여유274,432bytes.
SHA256: `ec6969350187d364dfe1fbe26bf764d6810cb2ae136ce0f9e88d6df4d90af390`.

정차 상태에서 r45만 설치·재부팅한다(r44를 먼저 설치할 필요 없음).
15초 뒤 BT 켜기/CarPlay 연결 확인. 안 되면10초 뒤 한 번만 재시도.
설정 시스템은 중앙 누름→우측 진입→로그 내보내기까지 양방향 회전→뒤로로 좌측 복귀를 확인한다.
조그 피드백을 추가 수집하려면 먼저 진단 로그 시작 후 재현하고 로그 종료/내보내기.
BT 부팅 기록은 시작 없이도 내보내진다. 전원 차단 전 ZIP을 보낸다. 공장 초기화/페어링 삭제/주행 필요 없음.

기존 BT 하위 진단 형식의 r43 표식은 의도적으로 유지된다. r45 설치 여부는 IMG SHA/배포파일로 구분한다.
실차 BT 복구·조그 완전성은 아직 미확인이다. CAN0% 및 독립 조도 전환도 미해결.
공개 첨부는 IMG와 체크섬만. 원본 ZIP/전체 검증 트리/VM 비밀번호·디스크는 공개하지 않는다.
source: r43 기반 별도 r45 브랜치. main merge/자동 flash 없음.

재현: r42 검증 트리와 Ubuntu를 준비하여 환경으로만 VM 암호를 전달한 뒤
`python -m tools.build_id6_r45`. 이후 `python -m tools.preview_id6_settings_jog BUILD_PATH`,
`python -m tools.package_id6_r45 BUILD_PATH --pytest-report build/r45-final-junit.xml`.
