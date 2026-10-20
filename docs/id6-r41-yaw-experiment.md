# r41: 사용자가 승인한 조향＋속도 회전율 전송 실험판

2026-10-21 사용자가 "그냥 ... 보내봐 한번"으로 미교정 추정값 전송 실험을 명시적으로 요청했다.
이 요청은 이전의 시뮬레이션 합격 조건부 적용과 구분된다. 이전 수치 결과나 `Evidence`를
합격으로 바꾼 것이 아니다. **실험을 켠 별도 IMG이며, 실차 정확도/아이폰 활용을 검증한 판은 아니다.**

## 변경 범위와 동작

- 검증된 r39 IMG/2,153파일 트리를 기준으로 `lib/libiap.so`, `lib/libid6native.so` 두 파일만 변경했다.
  홈·하위 UI/차량 선택/밝기/화면 끄기/기존 CAN 업데이트 흐름은 그대로다. r40 뒤로 그림 초안은 포함하지 않는다.
- 정상 체크섬을 통과한 channel5의 D0/11 BE16 조향 후보, D0/4355 속도 및 사용자 확인 D0/4354 P/R/D를 조합한다.
  새 48byte 원자적 IPC에 **실제 각 입력 도착 시각**을 저장한다. speed 수신으로 steering 시각을 갱신하지 않는다.
- 속도 광고20은 유지하고 실험 빌드에서만 gyro 광고21을 추가한다. GPS/GNSS/절대방위/가속도는 광고·조작하지 않는다.
- 동일한 CarPlay 세션/owner thread에서 아이폰의 `FFFA` 요청5가 있어야 `PAGCD`를 보낸다.
  요청4만 있거나 기존1/2/3 요청뿐이면 회전율을 보내지 않는다. 속도는 기존 요청4/PASCD/최대1Hz 그대로다.
- 회전율은 최대5Hz의 단일 최신 샘플. owner-loop의250ms timer만으로는 약4Hz가 될 수 있다.
  백그라운드 송신 스레드·블루투스 경로 주입·임의 소켓 탐색은 없다.
- 같은 세션 시작보다 오래된 입력, 다른 프로세스 세대, 미확인 기어, 입력 나이500ms 초과,
  speed/steering 도착 차이200ms 초과, 범위초과, 반복 샘플에서는 전송하지 않는다.
  값 변화 때만 오는 steering은 일정 커브에서도 빨리 차단될 수 있다. 오래된 값을 무제한 재송신하지 않는다.
- `FFFC`/해제/재연결/잘못된 시작 요청은 승인과 필터를 지운다. 전송 실패 샘플은 재생하지 않는다.

## 추정 모델: 측정·교정 사실과 혼동 금지

조향 word 영점536, 핸들1.05°/word, 증가 방향=좌회전, 조향비15, 휠베이스2.69m,
언더스티어 계수0.004125103s²/m를 이전 수치 연구의 **가정값**으로 사용했다.
이 값들을 설치 CAN44/사용자 차량에서 보정한 것이 아니다. 미지의 값을 교정 완료로 표시하지 않는다.

`yaw = signed_velocity * tan(front_wheel_angle) / (2.69 + K*velocity²)`.
ARM freestanding 구현은 float32와 제한된 각도 범위의 tan7차 다항식을 사용한다.
지연은 tau100ms의 backward-Euler 1차 모델이며 이전 Python의 exp 필터와 완전히 같은 구현은 아니다.
속도≤120km/h, 앞바퀴 각도≤0.7rad, |yaw|≤40°/s, |yaw*velocity|≤3m/s²를 확인한다.
필터 전후 모두 범위를 확인하며 정지 시0, 후진은 부호를 반대로 한다.

`PAGCD`는 **추정 평면 모델**을 3축 형식에 담는다. X/Y=0은 롤/피치를 측정한 결과가 아니라
평면 가정이다. Z는 조향＋속도에서 추정한 회전율이다. 현재 확인한 형식에 추정 오차/공분산을
표시하는 필드는 없다. 이 한계를 숨기거나 실제3축 자이로라고 주장하지 않는다.

형식 근거: 공개 보관 SDK의 [PAGCDSample 헤더](https://github.com/cvetaevvitaliy/carplay/blob/76e97ff9a1070e8b509339e3e7deef9cc6b92bff/carplay/sdk/AccessorySDK/Support/StringUtils.h),
[NMEA parser](https://github.com/cvetaevvitaliy/carplay/blob/76e97ff9a1070e8b509339e3e7deef9cc6b92bff/carplay/sdk/AccessorySDK/Support/StringUtils.c).
원본 코드를 복사하지 않고 확인한 reference seconds/count/offset/X/Y/Z degree/sec 필드를 별도 구현했다.
공개 보관 코드의 지원이지 현재 아이폰/Apple 인증이나 센서 융합 동작의 보증이 아니다.

**아이폰 GNSS 수신 상태를 알 수 없으므로 'GPS 끊길 때만 전송'하는 기능은 아니다.**
폰이 언제/얼마나 반영하거나 무시하는지 앱에서는 알 수 없다. 지도 진행 방향이 나빠질 수도 있다.
기존 시뮬레이션 경로 오차를 실제 티맵·카카오내비 오차로 바꾸어 주장하지 않는다.

## 로그와 실차 확인

설정의 진단 시작 → CarPlay 연결 → 정차/보통 경로의 좌우 회전 → 안전하게 정차 후 종료·USB 내보내기.
운전 중 조작하거나 시험을 위해 GPS를 강제로 끄지 않는다. 터널은 평소 경로에서 만나는 경우에만 비교한다.

USB의 `ID6-DIAG-NATIVE`에 기존 수집 외에 다음 고정 크기 파일을 추가한다.

- `carplay-yaw.status` 80byte: 광고/요청/시도 횟수/차단 이유/입력 나이/word/속도/계산값/마지막 반환값.
- `vehicle-yaw.bin` 48byte: 마지막 조향/속도/기어 원자적 snapshot과 서로 독립된 입력 시각.

요청/콜백 시도 횟수는 STOP·연결 해제 후 내보내도 남긴다. 파일을 계속 덧붙이지 않는다.
기존 이벤트/RX 수집의600초·4MiB 제한, 현재/직전 보존 방식은 변경하지 않는다.
`python -m tools.analyze_carplay_yaw_status <로컬ZIP또는status>`로 디코드한다.
상태의 `attempted`/정상 반환은 원래 송신 콜백 호출을 뜻하며 **아이폰 수신/내비 활용의 증거는 아니다.**
원본 ZIP은 ignored `build/device-logs/`에만 두고 GitHub에 올리지 않는다.

회전율 기능은 이 실험 IMG에서 요청 시 켜진다. 연결 불능·방향 이상이 있으면 시험을 중단하고
[검증된 이전 r39](https://github.com/HyosanL/carplay/releases/tag/id6-v5-r39)로 복귀한다.
자동 설치/MCU·CAN 플래시는 하지 않는다. CAN 업데이트0% 및 독립 조도 전환은 여전히 미해결이다.

## 이미지·검증

산출물: `build/id6-r41-20261021-074241-d42c16/UI-ID6-r41-experimental.img`.
20,443,708bytes / 설정 상한20,689,468bytes / 여유245,760bytes.
SHA256 `6e8e4e22409c5fdb695fee949093cce1df0ce1ead09cc5989067b07a2098f3da`.
실제 Linux mksquashfs(xz/128KiB), 커널 읽기 전용 마운트/전체 diff, `zkfw wrap`,
최종 IMG 재추출2,153파일 SHA256 대조를 통과했다. UI 등2,151파일은 r39와 동일하다.
Ubuntu native 수집/USB/기존 wake mock harness 및 홈UI harness 통과. 실기 보증과 구분한다.
회전율/기존 CarPlay/ARM ABI/차량/CAN/UI/로그 관련 **1,417 passed, 0 skipped**.
별도의 비실험 speed-only ARM 빌드에서도 기존 runtime18시험 통과.
회전율 ARM 시험은13종 word×6속도×3기어=234조합을 Python tan 기준식/범위 차단과 대조한다.
float32/tan 근사 일치 시험이지 실차 각도 교정 또는 아이폰 수신 검증은 아니다.

재현은 `python -m tools.build_id6_r41 --base <검증된r39빌드폴더>`.
그 폴더에는 r39 IMG, manifest.json, pack-tree가 필요하다. r39 릴리스/로컬 보존본에서 준비한다.
기존 Ubuntu의 localhost:2222/host-key와 ARM toolchain/squashfs-tools를 사용하며
비밀번호는 프롬프트 또는 ID6_VM_PASSWORD 환경변수로만 받는다. 저장하지 않는다.
다른 PC는 r41 릴리스 태그/브랜치를 체크아웃하고 bootstrap/개발 의존성을 설치한다.
