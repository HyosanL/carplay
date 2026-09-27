# ID6 v5 검증 후보 — 2026-09-27

> **최신 r14:** [배포 및 인수인계](id6-r14-release.md). 오래된 완료 로그를 순환 정리한다.

> **최신 r13:** [진단 수집 종료/용량 제한](id6-r13-bounded.md).
> 2582는 이제 수집을 종료한다. r12의 ‘내보내기만 수행’ 설명은 과거 상태.

> **최신 r12:** [Ubuntu 빌드 준비](id6-r12-ready.md). 게이지만 28px 아래 이동.
> 2580/2582, 화면 끄기, 밝기 수정 포함. 최종 크기는 Ubuntu 빌드에서 제한 검사.

> **최신 UI r11:** `build/id6-v5-r11-minimal-tree` 및 `build/id6-v5-r11-minimal`.
> 스포츠 디스플레이의 기존 하단 정보와 게이지 아래 설명 문구 제거. 속도/RPM·단위 유지.

> **최신 UI r10:** [id6-r10-open-surfaces.md](id6-r10-open-surfaces.md).
> 사용자가 지적한 회색 장식 패널을 제거하고 밝기 페이지처럼 열린 배경으로 정리.

> **최신 r9:** [id6-r9-delivery.md](id6-r9-delivery.md)가 아래 역사 기록보다 우선한다.
> 15초 복귀 제거, 속도/RPM 바늘 연결(수신+초기 진입), 금속 연결 카드와 하위 화면 정리.
> 새 트리/미리보기 준비. Ubuntu 패키징·실차 확인은 아직 하지 않았다.

> **최신 r8-final:** 설정 좌측 목록을 논리 x=60으로 복귀, 내용 패널은 100px 좌측 이동
> (다른 해상도 비례). 각 메뉴의 뒤로 **카드**는 유지한다. 화면 가장자리 BackButton은 숨김 유지.
> 연결 4종 및 동영상은 서로 다른 단색 서비스/기능 심벌로 변경했다.
> BT 32개 FTU는 순정의 모든 위치/크기/위젯 ID/텍스트/설정값/범위/표시상태/콜백을 유지하고
> 배경·그림·그림 표시 영역만 바꿨다. 기존 BackButton 숨김은 별도 마지막 단계다.
> 신규 테스트는 이 외형 키 3종(picTab/backgroundPic/iconPosition)만 제외하고 전체 FTU 동일성을 검사.
> 관련 114개 테스트 통과. 실제 Bluetooth 기능 복구/연결 성공을 보증하지 않는다.
> `build/id6-v5-r8-final-tree`, `build/id6-v5-r8-final` 최신 후보. Linux/실차 미검증.
> 미리보기 추가: Bluetooth 다이얼/연락처/기록, 언어/시각/후방카메라/시스템,
> 배경/Wi-Fi/연결 안내/동영상. 빈 동적 목록·선택기는 미리보기 렌더의 한계이며 기능 삭제가 아니다.
> Wi-Fi는 별도 1024×600 원본 화면으로 흰색 UI가 남아 있다. 모든 하위 화면 테마가 완료됐다고
> 주장하지 않는다. 네이티브 미리보기의 배경색/해상도 처리 누락을 수정해 실제 리소스에 맞췄다.
> Ubuntu 준비 폴더: `C:/Shared/id6-v5-r8-final`, 실행 파일 `build_id6_v5_user.sh`.

> **최신 r7-restored:** 홈을 사용자 선택 v4 그림/헤더/배치로 복구하고 전원 장식 삭제.
> 특정 차종 문구는 일반 문구로 유지. 하위 화면 장식 레일 삭제, BackButton 93개
> visible=false/touchable=false (모든 해상도, Bluetooth 포함). 위젯 ID와 콜백은 유지.
> Bluetooth 원본 복원에는 이제 이 표시/터치 속성 변경만 추가된다.
> `build/id6-v5-r7-restored-tree`, `build/id6-v5-r7-restored`가 최신 후보.
> 테스트 113 passed. r6와 libzkgui.so byte-identical: 화면/로그/밝기 코드는 변경 없음.
> Ubuntu 실행 경로는 `/home/user/Shared/id6-v5-r7-restored/build_id6_v5_user.sh`.
> 아직 Linux 패키징/실차 검증 전이며 설치용 IMG가 완성된 것은 아니다.

> **최신 후보 r6-community:** 사용자 지시에 따라 홈 본문은 **커뮤니티** 펌웨어
> `references/ext_ui/ui/HomePage` 원본을 사용한다. OTA 전체 카드 복원이 아니다.
> 새 모듈 `mods/id6_community_visuals.py`: 원본 콘텐츠 viewport + ID6 회색 헤더/
> 붉은 선택 띠/간격/반사, 하위 화면 좌측 레일과 실제 뒤로 버튼 이동.
> 파일: `build/id6-v5-r6-community-tree`, 미리보기: `build/id6-v5-r6-community`.
> 스포츠 화면은 `21-sports-design-NO-TELEMETRY.png` **별도 디자인 시안**이다.
> 실제 dash.ftu는 아직 교체하지 않았다. 속도/RPM 위젯은 확인했지만 마력/토크
> 입력 경로는 확인하지 못했다. 심볼 이름 검색만으로 신호 부재를 확정하지 않는다.
> 가짜 출력/토크 값을 표시하거나 RPM을 토크로 재표시하지 않는다.
> 아래 r1~r4 설명은 폐기된 이력이며 배포 대상이 아니다.

> **새 참고 사진 수령:** [사용자 지정 기준](../references/id6-user-20260927/README.md).
> v5-r4-stock은 로컬 실험이며 배포하지 않는다. 원본 전체 카드 복원은 ID6 화면 틀과
> 맞지 않는다. 다음 작업은 이 다섯 사진에 맞춰 홈/대표 하위 화면을 먼저 수정하는 것.
> 화면 끄기/로그/밝기 코드는 별도로 보존되어 있으나 실차 검증 전이다.

> **최신 변경:** 사용자 재거부로 v5-r1/r2/r3의 새 아이콘은 폐기한다.
> 이후 v5-r4는 OTA 원본 아이콘 복원 후보다. 아래 재현 아이콘 설명은 거부된 이력이다.
> 홈은 원본 이미지 비율을 유지해 5열에 맞추고 한글 제목만 상단에 추가한다.
> 하위 설정/미디어 아이콘은 원본 파일로 복원한다. ID6 아이콘 완성으로 보고하지 않는다.

## 상태

r6-community 확인: UI/ARM/grid 관련 테스트 180 passed.
공유 폴더 `C:/Shared/id6-v5-r6-community/tree`와 manifest의 1,204개 파일 해시 일치.
Ubuntu 셸 테스트/패키징은 아직 실행하지 않았다.
사용자 실행: `bash /home/user/Shared/id6-v5-r6-community/build_id6_v5_user.sh`.
성공 후에도 host wrap/unpack/manifest 검증이 필요하다. 현재 설치용 IMG는 없다.
미리보기 ZIP: `build/id6-v5-r6-community-previews.zip`.

사용자가 compact 설치 후 화면 끄기 실패(어두워짐/잠깐 꺼진 뒤 복귀),
2580→2582 USB 파일 없음, UI 완성도 부족을 보고했다. 기존 PC/VM 성공 기록은
이 실차 실패를 대체하지 않는다. 조도 전환/전조등 지연/CAN 업데이트 0%는 미해결이다.

v5는 새 후보 트리와 미리보기 단계다. Linux 패키징과 실차 확인은 아직 하지 않았다.
사용자가 Ubuntu를 직접 실행한다. 자동 플래시하지 않는다.

## UI

- 홈 5+3, 한글, 기존 메뉴 순서/콜백 유지. 특정 차량 모델명 문구 제거.
- 큰 일괄 생성 아이콘 atlas는 사용하지 않는다. 제목 띠의 작은 기능 아이콘과
  본문 콘텐츠를 분리했다. F20 그림만 기존 승인 그림을 유지한다.
- 실제 ID6 사진을 기준으로 새로 그린 헤더 아이콘, 사각 붉은 선택 띠,
  검은 하위 목록, 가는 경계선, 눈금 슬라이더, 평면 미디어 화면을 적용했다.
- BMW 원본 리소스를 추출한 것이 아니다. **원본과 픽셀 동일/최종 승인이라고
  주장하지 않는다.** 5열 및 앱 전용 메뉴는 사용자 요청에 따른 확장이다.
- 좌상단 전원 장식 삭제. 하위 화면의 홈 이동 아이콘은 전원 버튼이 아니므로 유지.
- Bluetooth 설정/통화/BT 재생 32개 layout은 OTA 원본 복원을 유지한다.
  복원은 Bluetooth 작동 복구 보장이 아니다.

## 화면과 밝기

- 기존 `backlightOff` 대신 공식 SDK의 `screenOff/screenOn` 경로 사용.
- 홈 x<160,y<100 전체를 700ms 누른 뒤 **손을 떼면** 끈다.
  다음 새 터치로 깨우며 해당 터치를 일반 앱 조작에 전달하지 않는다.
- 첫 실차 검증 후보에는 **15초 자동 화면 복귀**가 있다. 영구 화면 꺼짐 버전이 아니다.
- 물리 밝기 setter에서 40→38,41→40만 변경한다. 설정 저장값과 나머지 값은 그대로다.
  이는 확인한 setter 경로의 작은 조정이며 패널의 실제 휘도 감소율은 알 수 없다.
  PWM/register/sysfs 직접 쓰기나 0으로 강제 낮추기는 하지 않는다.
- SDK 근거: https://developer.flythings.cn/zh-hans/brightness.html
  밝기 0과 화면 종료는 같은 기능이 아니다. SDK 사용만으로 실차 원인 해결이 입증되진 않는다.

## 로그

- 2580: `/tmp/id6-rx-enabled` 생성, 앱 parser의 수신 HEX를 `/tmp/id6-rx.log`에 기록.
  `logcat` 실행 파일에 의존하지 않는다. 파일 최대 4MiB, epoch 초 단위 시각 포함.
  원래 UART 소비/프로토콜 처리/거절 ACK는 변경하지 않는다.
- 2580 입력 때도 USB 상태 스냅샷을 내보내며, 2582는 캡처 로그를 다시 내보낸다.
  두 명령 모두 셸 작업은 백그라운드로 실행한다.
- `/mnt/usb1`, `/mnt/usb2`, `/mnt/usb3`, usbotg/extsd 및 실제 하위 마운트,
  공백 경로 처리. usb2/3 누락은 수정한 코드 결함이지만 실차 실패 원인으로 확정하지 않는다.
- SDK 마운트 근거: https://developer.flythings.cn/zh-hans/tf.html
- logcat 스냅샷은 `timeout`도 있을 때에만 5초/8MiB 제한으로 보조 수집한다.
- USB run.sh 실행 없음. 완료 파일은 수신 로그 확보 보증이 아니다.
- 4MiB 도달 후 재부팅하기 전에는 더 기록하지 않는다. 캡처는 RAM 임시 파일이며
  재부팅 전에 2582로 내보낸다. 기기의 시계가 틀리면 기록 시각도 틀릴 수 있다.
- 생성 폴더의 `id6-rx.log`, `id6-log.status`, `t113_diag.txt`, `so.log`를 확인한다.
  로그가 안 나오는 문제가 실차에서 해결됐다는 증거는 아직 없다.

## 빌드 및 검증

빌더: `python -m mods.id6_v5 <새-tree-경로> <새-preview-경로>`.
최종 후보 경로 및 실행 결과는 아래 최신 산출물 항목을 따른다.

Ubuntu 공유 디렉터리에서 `bash build_id6_v5_user.sh`.
셸 테스트 → Linux mksquashfs xz128KiB → 커널 read-only mount/full-tree diff →
예상 wrapped 크기 20,689,468B 이하 확인 순서다. 이 상한은 확인한 OTA 크기이지
실측 파티션 크기가 아니다.

이후 호스트에서 `zkfw wrap --max-bytes 20689468`, `zkfw unpack`,
`tools.verify_release_tree`의 manifest 전체 해시 비교가 필요하다.
`zkfw pack`으로 대체하지 않는다. 기존 출력은 덮어쓰지 않는다.

검증은 ARM 에뮬레이터/정적 UI/호스트 테스트다. 실기 설치·터치·밝기·Bluetooth·USB는 별도다.
