# 구형 앱 CAN 업데이트 방식 비교 / OTA 서버 재확인

2026-10-09 사용자 요청에 따라 원본 IMG를 메모리에서 읽고 실제 ARM 코드를 실행했다.
기기 I/O, 펌웨어 변경, flash, 새 IMG 생성은 없다.

## 비교 대상

| 로컬 파일 | 앱 내 빌드 | CAN 시작 명령 / 최종 wire |
|---|---|---|
| update2411.zip 내 update.img | 20241107 | 4C10/04/00 / AA5500054C1004009B |
| update2412.img | 20241123 | 동일 |
| update2603.img | 20260304 | 동일 |
| update2607.img | 20260709 | 동일 |
| update2607latestOTA.img | 20260910 | 동일 |

원본 파일은 references/firmwares/. 전체 libzkgui.so를 다시 추출할 필요 없이
zkfw container/SquashFS reader로 /lib/libzkgui.so 하나만 메모리에서 읽는다.

각 버전의 CAN 시작 payload 구성 명령을 실행하고 sendProtocolTo 인자를 수집했다.
다음 별도 실행에서 각 버전의 실제 sender 및 checksum 함수를 실행했다.
2024 checksum 함수의 PLT는 에뮬레이션 RAM에서 원본 함수로 연결했으며,
checksum 결과를 mock하거나 원본 IMG를 수정하지 않았다. UART endpoint만 passive mock.
모든 버전: channel5/type4C/payload10 04 00, wire AA55 0005 4C 10 04 00 9B.
따라서 현재0%에서 '구형 시작 명령으로 바꿔 보내기'는 같은 바이트를 다시 보내는 것이다.

## 시작 응답 조건

모두 DE subtype10, target4, status0을 검사한다. nonzero1/2/255는 CAN 전송에 진입하지 않는다.
DE00/00도 모든 버전에서 시작 승인으로 처리되지 않는다.
실행한 entry/accepted/returned 주소:

| 앱 | subtype entry | CAN accepted | returned |
|---|---|---|---|
| 2411 | 0be134 | 0be240 | 0bdffc |
| 2412 | 0be9fc | 0beb08 | 0be8c4 |
| 2603 | 2321bc | 23230c | 231f38 |
| 2607 | 267710 | 267860 | 26748c |
| 2609 | 26b514 | 26b664 | 26b290 |

주소는 libzkgui ARM virtual address이며 MCU/CAN Cortex-M payload 주소와 다르다.
5버전 시작/wire,5버전×4status,5버전 DE00/00 = 30개 회귀 시험 통과.

## 파일/타이밍/후속 형식 정적 비교

5버전 CAN 시작 뒤 timer13/5000ms를 등록하는 명령이 있다.
파일 이름can_tk668_bmw.mce는 유지된다. 2024 로더0b9994는 총길이에서128byte를 빼고,
0b99b8의lsl10/0b99bc ubfx10으로1024byte block을 구성하며 마지막 block은FF padding한다.
최신 로더267f30..268438도128byte header/1024byte block 형식이다.
2024 CAN 시작승인 후0be2b8..0be2ec, 최신26b6dc..26b710은
type4C의6byte metadata payload를 구성한다. subtype11/target4/추가04/count-high/count-low
형식이며 남은 byte는status0으로 초기화된다. 내부 저장 offset/레지스터는 다르다.
모든 파일 I/O 및 데이터 block 재시도/종료 상태머신 전체를 동등성 증명한 것은 아니다.
그러나 현재는 이 후속 단계 이전인 시작 승인 부재에서 멈춘다.

현재 관찰상 최신 앱이 구형과 다른 시작/승인 규칙을 사용해 실패한다는 증거는 없다.
이 비교는 현재 설치 MCU/CAN bootloader와 호환된다는 증명도 아니다.
MCU/CAN 경로는 [올바른 링크주소 중계 분석](can-mcu-relay-audit-2026-10-09.md)을 함께 참조.

## 서버 live 재확인

https://szhj-ota.oss-cn-hongkong.aliyuncs.com/t113-hp/can_tk668_bmw.mce

- Content-Range total322,252,854bytes; MCE magic 아님, ZIP magic PK0304.
- ETag C8256136AE9FB9CDF5B75EC418ADD605.
- Last-Modified2025-08-13 07:16:37GMT.
- range 앞512bytes, tail65,536bytes와central directory94,135bytes만 읽었다.
  ZIP 항목485개, PDF152개, .mce/.bin/.hex 파일0개.
  can_tk668_bmw123.mce/라는 디렉터리 이름은 MCE 파일이 아니다.
- mcuUpdate_tk1130_05.mce와107update.bin도 같은322,252,854bytes/ETag/ZIP signature.
- 아래 제한된 대체 object 이름은 전부404:
  can_tk668_bmw-new.mce, can_tk668_bmw_hd44.mce, can_tk668_bmw113.mce,
  can_tk668_bmw123.mce, can_tk668_bmw.mce.zip, can_tk668_bmw.zip,
  canUpdate_tk668_bmw.mce, ota_version-new.xml.
- ota_version.xml은213bytes 앱 manifest로20260309-01을 가리킨다. CAN 최신판 목록이 아니다.
- bucket list-type=2&prefix=t113-hp/can은403AccessDenied. 디렉터리 전체를 열람하지 못했다.
  확인한 URL 주변에서 유효한 최신 CAN 파일을 발견하지 못했으며,
  비공개/다른 이름의 object 존재까지 없다고 단정하지 않는다.

대용량 본문은 다운로드하지 않았다. 올릴 수 있는 새 CAN 펌웨어를 확보하지 못했다.
단지 이름/날짜가 최신인 파일도 model/board/checksum/실기 호환 확인 없이 flash하지 않는다.

## 재현

py -3 -m tools.compare_can_update_versions

py -3 -m tools.probe_can_ota_server

py -3 -m pytest tests/test_can_update_versions.py tests/test_probe_can_ota_server.py -q

server probe는 고정된 관련 URL의 소량range만 읽으며 전체 대용량 다운로드 경로가 없다.
서버 목록/파일은 시간이 지나면 바뀔 수 있으므로 위 결과는 조회 시점의 기록이다.
