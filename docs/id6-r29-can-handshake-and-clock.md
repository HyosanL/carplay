# ID6 r29 — CAN 시작 응답 조사 / 로깅 시각 변경 보호

## 실기 r28 기록에서 확인한 내용

2026-10-09 사용자가 CAN 업데이트 및 라이트 조작 후 보낸 ZIP을 로컬
ignored build/device-logs/native-r28-20261009에 보관했다. 원문은 업로드하지 않는다.
이 문서는 식별정보 없는 집계와 코드 분석 결과만 포함한다.

- events 684건, 체크섬 유효 RX 65프레임, 모두 channel5.
- 파일 /mnt/usb1/can_tk668_bmw.mce: 전체78,624 / payload78,496bytes.
  선언 길이 및 합계004e2ad9 일치. 헤더 model d4500a_08,
  build202410310947, version20, board138. 보관된 판매자 파일 메타데이터와
  일치하지만 로그에는 전체 파일 SHA256이 없으므로 동일 파일 확정은 아니다.
- 0x4C payload10/04/00 시작 요청 두 번, UART write 각각9/9bytes 성공.
  성공 반환에서 errno11은 남아 있던 값이며 쓰기 실패의 증거가 아니다.
- 기대한 DE10/04/STATUS 없음, 데이터 블록 송신도 없음.
  수신 DE00/00 네 개는 시작 ACK가 아니다. dropped1이므로 완전 무손실 주장은 금지.
- 8D 신호1,1,0,1,0,1. 앱 요청은 야간SDK38 / 주간SDK100으로 변한다.
  SDK readback100과38 확인. 물리 조도/휘도 또는 스위치 조작 시각은 기록되지 않았다.
- seq83에서 epoch가32,399초 뒤로 이동. 기존 r28 wall-clock 기준600초 제한에 결함.

## 실제 최신 OTA 코드 추적 / 에뮬레이션

기준 build/base_ota/lib/libzkgui.so, OTA20260910. 과거2603 주소와 혼동하지 않는다.

- 시작 callback269c60 → sendProtocolTo(channel5,type4C,payload10/04/00).
- 269c70: timer13/5000ms. timer13 경로263434에서 같은 요청 재송신.
- sender118554 및 checksum1180c4 실행 결과:
  AA55 0005 4C 10 04 00 9B. 최신 OTA는 2의 보수 체크섬을 사용한다.
  보관 CAN MCU의 다른 링크 additive checksum과 혼동하지 않는다.
- DE 처리26b514: 첫 payload10만 시작 응답 분기로 진입.
- 26b650: 대상4(CAN). 26b65c: STATUS0만 전송 단계 진행,
  nonzero는26b290 반환. STATUS0/1/2/255 및 DE00/00 경로를 실제 ARM 실행으로 확인.
  이 분기나 상태값은 바꾸지 않는다. 날짜/현재 CAN 버전 검사로 거부했다는 증거 없음.
- 보관된2024 MCU firmware에도 4C/10/04 처리와 하위 링크 전송 경로가 있다
  (payload offset0f3e..0f5c; 실제 링크주소08004f3e..08004f5c,
  [2026-10-09 주소 재검증](can-mcu-relay-audit-2026-10-09.md)). 하지만 현재 실기 MCU는0_00_94이며 보관된 MCU와
  동일하다고 볼 수 없다. 앱 UART 성공만으로 MCU→CAN 중계를 입증하지 못한다.

## 조도 대체 값 조사

D0 43/5C/03/0A..0D는 조도값이 아니다. 최신 OTA1d1654의 ldrh,
1d1664 rev16,1d1678 protocol state+5F0 저장 및 rotate2 로그/8000 상한 처리,
286224..286230의 같은 필드 저장을 확인했다. 두 바이트03/0A..0D를
big-endian으로 읽으면778..781이며 엔진 회전수 경로이다.
보관 CAN firmware08000d64는 기존 illumination 상태를 결정하고08001e94에서
8D bool을 전송한다. 별도 조도 전달을 확인하지 못했으므로 앱 RPM을 조도로
재해석하거나 전조등 타이머로 대체하지 않는다. 32E 의미/임계값은 실차 미검증.

## r29 변경

- 진단600초 제한을 CLOCK_MONOTONIC으로 변경. 벽시계±9시간 변화에도 동일.
  monotonic 함수 부재/읽기 실패는 수집 시작 거부 또는 중단·export로 fail-closed.
- 최종 UartContext::send 입력 버퍼 WIRE_BEGIN/WIRE_DATA 추가.
  이는 write 전에 넘긴 프레임이며 실제 핀 송신/상대 수신 보증은 아니다.
  context를 protocol channel로 추측하지 않고 channel0(미분류)으로 기록한다.
- DE subtype/대상/상태 분기를 수동 변경 없이 계측. GPR/CPSR/VFP/FPSCR 보존.
- PC 분석기는 wire와RX를 분리하고 wall-clock backward jump를 표시한다.
- UI3+3,28차종/저장·재부팅,최저38/최대100,화면끄기 코드는 그대로.
  승인 우회·새 CAN 펌웨어·MCU flash·자동 기기 연결 없음.

## 검증 / 실기 다음 단계

379개 빌드 관련 pytest 및 Ubuntu native harness/ARM helper build 성공.
추가 최신 OTA 프로토콜6개 시험, 패킷·분기 및 clock-failure 회귀 확인.
Linux mksquashfs xz/128KiB, read-only kernel/full-tree diff, wrap 및 최종2,145파일
SHA256 일치. UI-ID6-r29.img20,398,652bytes / 제한 대비290,816bytes 여유.
IMG SHA256377aede402de02e795fad05ffa5f37147a5dde7fdab8b688b7b9e386606ccff7.
빌드 검증이지 r29 기기 설치/동작 검증이 아니다.

새 IMG 설치 후 설정의 진단 시작 → CAN 업데이트1회 → 약15초 대기 →
라이트 전환 → 종료/USB내보내기. 기존 판매자 원본 CAN 파일을 그대로 사용하며
업데이트 승인이 없는 상태에서 강제 데이터 전송하지 않는다.
WIRE가 정상이고 승인 응답이 계속 없으면 MCU→CAN 링크/실제 부트로더 절차
확인이 필요하다. 사용자는 CAN 박스 라벨을 확인할 수 없다고 답했다.
추가 하드웨어 식별/중간 링크 계측 없이 해당 단계의 원인은 확정 불가.
판매자 전달용 최소 문의: 앱0_00_94 MCU에서 CAN 시작4C10/04/00 요청 성공,
DE10/04 승인 부재, 파일d4500a_08/202410310947/version20/board138 정상.
정확한 지원 CAN 모델, 전용 업데이트 모드 및 MCU 중계 호환성 확인 요청.

재개: codex/id6-r29-release-20261009 / id6-v5-r29. main 변경 없음.
