# r51 — 터널별 USB 저장 및 다음 측정 복귀

## 확인된 문제

r50 실차 ZIP에서 일반 `ID6-DIAG-NATIVE`에는 약60.848초의 차량 프레임313개가 남았으나,
`ID6-TUNNEL-000001`에는 소유 표식만 있고 COMPLETE와 실제 기록 파일이 없었다.
저장이 실패했으므로 미저장 기록 보호 조건이 다음 측정을 막았다. 버튼만 초기화하면
기존 기록을 덮어쓸 수 있어 그 안전장치는 해제하지 않는다.

원본 앱은 musl ARMhf 환경이며 readdir의 파일명을 반환주소+19에서 읽는다.
우리가 GNU ARM 컴파일러로 만든 helper는 glibc 기본 ARM32 구조체에 따라 +11에서 읽었다.
또 원본 lseek는64bit offset 인자인데 helper는32bit offset 인자로 호출했다.
Ubuntu64 native C 시험만으로는 이 ARM32 대상 libc 차이를 잡지 못했다.
실차 프레임/원본 ZIP은 ignored 로컬에만 보관하고 공개 자료로 올리지 않는다.

사용자 확인상 측정 시작 때 전조등은 이전 터널에서 나온 뒤 소등 지연 중이라 이미 켜져 있었다.
시작 밝기38과 중간 야간1은 새 터널 진입/새 점등의 증거가 아니다. 조도나 터널 판별을 고쳤다고 하지 않는다.

## 수정

- native helper 시스템 헤더에 `_FILE_OFFSET_BITS=64`를 먼저 적용하고 ARM 컴파일에도 명시한다.
- off_t8byte, dirent inode8byte/offset8byte/name offset19를 빌드 시 정적 검사한다.
  규격이 다르면 잘못된 helper를 생성하는 대신 컴파일 실패로 중단한다.
- runtime의 기존 musl `lseek`에64bit offset을 맞게 전달한다. 기존 `readdir` 반환값도
  원본 앱과 같은 레이아웃으로 읽는다. target libc 자체나 GUI/BT/libiap는 바꾸지 않는다.
-64bit 파일 크기 비교를32bit unsigned long으로 줄이지 않아4GiB 이상 파일도10MiB 제한에서 차단한다.
- 일반/터널 내보내기에 `runtime-file-abi.txt`를 추가하여 설치 helper의 빌드 규격을 확인할 수 있게 한다.
- 실패한 회차의 재저장/다음 시작 차단, 완료 회차 불변/외부 파일 보호,64회차/회차10MiB 상한은 유지한다.

저장이 성공하면 기존 상태 갱신에 따라 **터널 진입 시작**으로 돌아간다.
실패를 성공으로 처리하거나 미저장 기록을 지워 다음 측정을 여는 방식이 아니다.
재부팅/설치 전 미저장 RAM 기록은 영구 보관되지 않으니 기존 일반 진단 ZIP을 보관한다.

## 설치 후 우선 확인 — 주행 없이 가능

1. 정상 USB를 연결하고 정차 상태에서 설정 → 시스템 → **터널 진입 시작**을 누른다.
2. 준비 완료 후 몇 초 기다렸다가 **터널 종료 / 저장**을 누른다.
3. 저장이 끝나 **터널 진입 시작**으로 돌아오는지 확인한다.
4. 같은 동작을 한 번 더 반복한다.
5. USB에 서로 다른 두 개의 `ID6-TUNNEL-숫자` 폴더가 생기고 각 폴더에
   `id6-rx.log`, `tunnel-session.txt`, `tunnel-signals.tsv`, `COMPLETE`가 있는지 확인한다.

r50에서 남은 미완료000001 폴더를 지울 필요는 없다. 보호를 위해 남겨두고 다음 번호로 이어간다.
따라서 새 기록은000002/000003처럼 시작할 수 있다. COMPLETE 없는 옛 폴더는 성공 회차가 아니다.
주차 상태의 두 회차 보관 확인 후에 터널 실험을 다시 진행한다.
다시 실패하면 일반 진단 ZIP과 생긴 터널 폴더들을 보내며, 기존 자료를 삭제/초기화하지 않는다.

## 검증 범위

- Ubuntu C harness12개: 홈 바로가기/BT/설정/화면끄기/로그, 터널 종료·재시도·다음 시작,
  연속10회 독립 보관, 재부팅 번호, 외부/미완료/링크 보호,64회차 및10MiB 상한.
  sparse4GiB 이상 파일 거부도 추가한다. 실제 USB 대신 격리된 Linux 파일시스템 fixture다.
- 실제 배포 ARM helper를 Unicorn에서 실행하는12사례:
  r50이 원본 규격+19에서 실패하고 옛+11 대조군은 통과하는 현상 재현,
  수정 helper의+19/64bit seek 호출·반환, 크기0/57/10MiB/초과/4GiB이상/오류,
  링크/디렉터리 거부, action88의 미저장 차단 및 저장 후 다음 시작.
  libc 반환값은 원본 규격의 합성 입력이며 물리 기기 syscall 측정이 아니다.
- 기존 회귀 전체와 실제 Linux mksquashfs xz128KiB/읽기전용 kernel 전체 비교,
  root:root0770 전체inode 및 최종 IMG 추출 파일 SHA gate를 통과해야 패키징한다.
- 최종 추출된 helper에도 ARM12사례를 다시 실행한다. 결과가 빌드 전 보고서와 다르면 중단한다.

정확한 최종 파일·크기·해시·시험 수는 `releases/id6-v5-r51/verification.json`과
`arm-file-abi-verification.json`을 따른다. r50 대비 변경 내용은 native helper 한 파일이어야 한다.
실차 r51 반복 저장은 사용자가 위 절차로 확인하기 전까지 미검증이다.
홈 바로가기 수정/기존 UI/BT/libiap를 보존하며 CAN0%/독립조도/아이폰 GPS 대체는 미해결이다.
자동 flash/main merge를 하지 않는다. 공개 릴리스 첨부는 IMG와 체크섬뿐이다.

## 재현

`python -m tools.build_id6_r51`

정확한 배포 r50 트리와 IMG, 승인된 Ubuntu SSH 환경이 필요하다. source SHA를 동결하고
빌드 중 수정되면 중단한다. VM 비밀번호는 일시 환경변수로만 전달하며 기록/소스에 저장하지 않는다.

`python -m tools.package_id6_r51 <build-dir> --pytest-report build/r51-final-junit.xml`

`python -m tools.verify_native_fs_abi <final-extracted/lib/libid6native.so>`
