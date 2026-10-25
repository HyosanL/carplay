# r50 — 홈 CarPlay/Android Auto 바로가기 표시 경로

## 사용자 실차 증상과 증거 범위

사용자는 CarPlay 연결 시 원래처럼 투사 화면으로 자동 진입하지만, 홈으로 돌아오면
CarPlay 바로가기가 나타나지 않는다고 보고했다. 따라서 연결 자체 불가/BT OFF와 구분한다.
현재 증상에 대한 새 실차 ZIP은 없으므로 PC 재현을 실차 원인 확정으로 바꾸지 않는다.

기존 `mods/id6_home_ui.h`는 `dlsym(NULL, "_ZN2lk15get_lylink_typeEv")` 한 경로만 사용했다.
함수 포인터가 없으면 family=0으로 처리하여 터치/조그 바로가기를 모두 숨긴다.
GUI 내부 원래 투사 연결·자동 진입 코드는 이 helper 검색 실패와 독립적이다.

실제 Linux 로더에서 RTLD_LOCAL GUI 플러그인과 그 플러그인의 dlsym PLT 주소를 만들었다.
호출자가 helper 쪽인 원래 형태에서 global 조회가 실패하는데도 GUI 핸들 조회는 성공하는
실패 모드를 재현했다. 단순 C wrapper 내부에서 dlsym을 호출하면 호출자 scope가 달라져
실패를 숨기므로 시험 플러그인은 PLT tail jump 형태를 사용한다.
이는 실제 기기가 반드시 그 로더 scope라는 직접 증거는 아니다.

## 수정

- 기존 global 검색이 성공하면 그대로 사용한다.
- 실패할 때만 dispatcher가 전달한 GUI 소유 dlsym PLT의 `dladdr`로 소유 경로를 확인한다.
- 그 **이미 로드된** 경로를 RTLD_NOW|RTLD_NOLOAD로 잠깐 참조하여 getter를 검색하고
  참조를 닫는다. 새 GUI 로딩/RTLD_GLOBAL 승격/두 번째 CarPlay 연결은 하지 않는다.
- 검색 실패 시 연결된 척하지 않고 기존과 같이 숨긴다. Bluetooth 연결만으로 CarPlay를 추정하지 않는다.
- 기존 getter 1/2=CarPlay,3/4=Android Auto 기준과 홈 첫 페이지/하위 화면/blank 조건을 유지한다.
- 기본은 회색, 터치 누르는 동안 또는 바로가기 자체 조그 선택 상태에서만 빨간색이다.
  조그는 내비게이션→연결 바로가기→커뮤니케이션 순서이고 가운데 누르면 기존 투사 화면을 연다.
- 홈 그림·FTU·GUI 바이너리·BT daemon·libiap를 바꾸지 않는다. 연결 시 자동 진입도 보존한다.

## 진단과 실차 확인

일반 진단/터널 USB 내보내기에 `home-link-status.txt`를 추가했다. UI thread에서 관측한 값만
캐시하여 내보낸다. USB worker에서 GUI나 휴대폰 API를 새로 호출하지 않는다.

- `lookup`: global / owner_noload / unavailable.
- `last_type`: 마지막 getter 반환값. -1은 미관측/조회 실패다.
- `last_home_visible`, `last_page`, `last_show_requested`: 마지막 표시 조건.
  show -2는 버튼 컨트롤 부재, 음수 기본값은 미관측이다.
- `button_picture_api`: SDK 상태 그림 함수 조회 여부.

이 파일은 **표시 요청**의 진단이며 패널에 실제 그려졌다는 증거가 아니다.
전달받기 전 폰 개인정보나 세션 데이터는 공개하지 않는다.

정차 상태에서 설치 후 다음 순서로 확인한다.

1. CarPlay 연결 → 자동 투사 진입 확인 → 홈 첫 페이지로 돌아온다.
2. 내비 카드 아래 Apple CarPlay 바로가기가 회색으로 보이는지 확인한다.
3. 바로가기를 누르면 투사 화면으로 돌아가는지 확인한다.
4. 홈에서 조그로 내비 제목→바로가기→커뮤니케이션 이동한다.
   바로가기에서만 빨간색 선택이 보이고 가운데 누르면 CarPlay로 돌아가야 한다.
5. 연결 해제 시 바로가기가 사라지는지 확인한다. AA도 가능한 경우 같은 방식으로 검사한다.
6. 여전히 보이지 않으면 홈을 한 번 연 뒤 일반 ‘로그 종료/내보내기’로 ZIP을 전달한다.
   `home-link-status.txt`로 조회 실패/다른 type/잘못된 페이지/그림 API 문제를 나눈다.

## 패키지와 검증

정확히 배포된 r49 pack-tree를 기반으로 native helper 한 파일만 교체한다.
r49 터널 다회차 보관/재시도/상한과 기존 화면끄기·설정 조그·밝기 동작은 보존한다.
실제 Linux 로더 scope 시험＋기존11 C harness, 회귀시험, ARM helper 컴파일,
Linux mksquashfs xz/128KiB → read-only kernel 전체 비교 → 모든 inode0770/root:root →
최종 IMG 추출 전체 SHA 검증을 통과한 파일만 배포한다.
최종 결과·개수·크기·해시는 `releases/id6-v5-r50/verification.json`을 따른다.

빌드: `python -m tools.build_id6_r50`.
패키지 gate: `python -m tools.package_id6_r50 <build-dir> --pytest-report build/r50-final-junit.xml`.
승인된 Ubuntu SSH와 r49 기준 트리가 필요하다. 자격증명/VM 디스크/raw 로그는 올리지 않는다.
공개 릴리스 첨부는 IMG/체크섬만이다. 자동 flash/main merge는 하지 않는다.

실제 r50 홈 표시/CarPlay/USB는 기기 확인 전까지 미검증이다.
CAN 업데이트0%/독립 조도/터널 플래그/아이폰 GPS 대체가 해결됐다는 의미는 아니다.
