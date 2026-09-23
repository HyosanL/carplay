# CANBUS 업데이트 재조사 — 2026-09-23

## 결론과 증거 범위

최우선 목표는 전조등 소등 지연과 무관한 조도 기반 주야간 전환이다.
판매자 확인 CAN 펌웨어도 업데이트 0%에서 멈췄다는 기록을 찾았다.
현재 자료로 확정되는 앱의 문제는 **CAN 업데이트 거절 응답을 사용자에게 표시하지 않는 것**이다.
이 기기에서 실제로 거절 응답을 보냈는지, 아예 응답하지 않았는지는 원시 수신 로그가 없어
아직 구분할 수 없다. 날짜 변경, 체크섬 변경 또는 호환성 검사 우회로 해결됐다고 할 근거는 없다.

확인 범위: 로컬 Git 개발 브랜치 및 관련 커밋, docs의 설치/분석/펌웨어 이력/진단/OTA/
에뮬레이터 문서, 보관된 펌웨어 ZIP과 앱 이미지, build의 CAN 패치와 앱 산출물,
C:\Shared의 VM 빌드 자료. 이 범위에서 실제 장치의 t113.log, so.log, t113_diag.txt,
업데이트 패킷 캡처는 찾지 못했다. 문서에 남은 사용자 보고와 실제 로그를 구분해야 한다.

초기 main에는 README만 있었지만 소스가 삭제된 것은 아니었다.
전체 소스와 기록은 로컬 zkfw-toolkit-and-mods (cd50ecf)에 있다.
이번 작업은 이를 기반으로 만든 codex/canbus-update-investigation에서 진행했다.

## 찾아낸 실기 기록

docs/INSTALL.md의 2026-09-20 기록:

- 판매자는 2024-11 이후 CAN 펌웨어가 없다고 확인했다.
- 원본 can_tk668_bmw.mce도 0%에서 멈췄다.
- CAN 표시가 과거 can-bm-00-241031-001에서 can-bm-00-bm113-hd44로 달라져 있었다.
- hd44 표시는 첫 실패한 업데이트 시도 **이전**부터 있었다.
- iDrive, 문 열림 표시, 후진 카메라 전환은 작동했다.
- 당시 앱은 2603 계열이었다.

따라서 수정한 CAN 패치가 이 현상을 처음 만들었다는 설명은 기록과 맞지 않는다.
버전 문자열 차이는 보관된 코드와 실행 중 코드/보고 경로의 불일치 단서이지,
새 버전 존재나 특정 보드 불일치의 확정 증거는 아니다.

## 바이너리로 재확인한 사항

보관 ZIP: references/old version 20241107BM113.zip
내부 파일: 20241107BM113/can_tk668_bmw.mce

- 78,624 bytes; payload 78,496 bytes; 128-byte header.
- SHA-256: 00b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e
- 빌드 날짜 @0x34: 202410310947; u16 @0x44: 20; u16 @0x46: 138.
- payload 합계 @0x74는 일치한다. 이것은 무결성 검사이며 장치 호환성 보증이 아니다.
- mce-origdate와 mce-newdate의 차이는 날짜 필드의 5바이트뿐이다.

2603 원본 libzkgui.so의 수신 처리:

- type 0xde, payload 10 04 STATUS가 CAN 업데이트 시작 응답이다.
- 0x2322ec에서 대상 4(CAN)를 검사한다.
- 0x232300에서 상태를 읽고, 0x232304에서 0과 비교한다.
- 0x232308의 BNE는 0x231f38로 돌아간다. 오류 안내가 없다.
- STATUS=0만 0x23230c로 진행한다.
- tests/test_canbus_diagnostics.py는 실제 ARM 명령을 Unicorn으로 실행해
  STATUS 0/1/2/255의 이 분기를 검증한다.

이것은 **앱에 오류가 표시되지 않는 이유**를 입증한다. 이 기기가 어떤 상태값을
실제로 보냈는지는 별도 캡처가 필요하다. 알려지지 않은 상태값의 뜻을 임의로
"버전 불일치" 또는 "날짜가 오래됨"으로 해석하면 안 된다.

## 서로 다른 실패를 혼동하지 않기

1. 초기 CAN 파일 이름의 _0x32E 접미사: 앱이 정확한 can_tk668_bmw.mce 이름만
   찾기 때문에 발견되지 않았다. 이름은 이전 작업에서 수정됐다.
2. 앱 .img의 "패키지 형식 오류": 재패키징 후 MD5 seal을 갱신하지 않은 문제와,
   자체 SquashFS writer의 kernel mount 실패였다. CAN .mce와 별개다.
3. 정확한 이름의 판매자 원본도 0%: 현재 남아 있는 시작 응답/수신 경로 문제다.
4. 화면 끄기: f0c33b9에서 DOWN=0을 DOWN=1로 고쳤고, a5d85db에서 resetUserTimer를
   registerUserTimer로 바꿨다. 실기 백라이트 함수 동작은 아직 미확인이다.

**이번에 확인한 배포 파일 불일치:** build/UI-carswap-screenoff.img를 실제로 풀어 보면
코드 cave의 0x680998에서 mainActivity::resetUserTimer(0x1f11a0)를 호출한다.
따라서 이 파일은 최신 소스의 타이머 수정이 반영되지 않은 구버전이다.
반면 UI-carswap-screenoff-diag.img와 UI-ota-community-diag.img의 라이브러리는
현재 소스에서 재생성한 해당 diag 라이브러리와 바이트 단위로 일치했다.
사용자가 어떤 파일을 마지막에 설치했는지는 기록만으로 확정되지 않는다.

daynight-findings.md에는 "0x202가 없다"는 잘못된 초기 분석과 이를 뒤집은 §4f가
함께 있다. 실제 코드는 상대 비교(0x1f7+0xb)로 0x202를 처리한다.
§6의 추가 지연 제안은 현재 목표와 맞지 않아 채택하지 않는다.
조도 패치의 임계값 2/4, 실제 F20의 0x32E byte0 의미는 실차 캡처로 검증해야 한다.

## 이번에 준비한 진단 기능

mods/canbus_diagnostics.py:

- mce: MCE 길이·체크섬·날짜·모델·해시를 검사한다.
- enable-rx-log: 앱의 기존 수신 HEX logger 조건만 BNE→B로 바꾼다(1바이트).
  검증한 parser 구조가 다르거나 이미 패치됐으면 중단한다.
- log: logcat의 zkgui HEX 수신 기록을 조립하고 체크섬이 맞는 CAN 응답을 해석한다.
  accepted/refused와 원시 상태값, 버전 응답을 표시한다.
  응답이 없다는 결과는 캡처 누락/로그 기능 미작동과 구별되지 않으므로 확정 진단하지 않는다.
- stage: 기존 2603 커뮤니티 UI와 사용자 차량 타일을 유지한 새 진단 트리를 만든다.
  타이머 수정과 2582 USB 수집 기능을 포함한다. CAN 펌웨어는 포함하지 않는다.

진단 앱 이미지: build/UI-canbus-diagnostics-20260923.img
크기: 21,422,652 bytes. 평소 사용하는 UI 테마를 ID6로 변경하지 않았다.
기존 산출물은 덮어쓰지 않았다.
SHA-256: c0fc4cffb04c0d36ff0b2f0829215571abdecd23f4c167d48742e43abf91a599
원래 커뮤니티 앱과 비교한 변경 파일은 lib/libzkgui.so와 차량 타일 PNG 두 개뿐이다.
958개 파일 전체에 대해 Linux kernel 마운트 후 diff와 최종 .img 재추출 비교를 통과했다.
CRC/MD5 seal도 통과했다. 이것은 PC/VM 검증이며 실기 설치 성공을 의미하지 않는다.

검증 결과:

- `py -3.12 -m pytest -q -m "not slow"`: 151 passed, 2 skipped, 10 deselected.
  두 건은 Windows PATH에 bash/sh가 없는 기존 USB runner 셸 테스트이고,
  10건은 slow 표시 테스트를 제외한 것이다.
- 새 진단 테스트 13건 통과: 원본 파일 무결성, 실제 앱의 무음 거절 분기,
  2603/OTA 수신 로그 분기, 잘못된 바이너리 패치 거부, 분할 로그 및 잘못된 체크섬 처리.
- Linux VM: `KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK`; 최종 .img도 958개 파일 재추출 비교 통과.
- 작업 중 켠 빌드 VM은 검증 후 종료해 원래 상태로 돌려놓았다.

## 차량에서 필요한 확인

장치에 자동 연결하거나 플래시하지 않았다. 아래는 사용자가 기존에 사용하던 앱
업데이트 절차로 직접 수행할 실기 확인이다. 주차 상태에서 진행한다.

1. 현재 System/App/Mcu/Car/Canbus 표시를 기록한다. 앱이 기록의 2603과 달라졌다면
   이 2603 기반 이미지를 설치하기 전에 현재 기준으로 진단 이미지를 맞춰야 한다.
2. 위 진단 **앱 이미지**를 설치하고 정상 UI·iDrive 동작을 확인한다.
3. 공장 비밀번호 입력란에서 2580 → OK로 로그 수집을 시작한다.
4. 버전 화면을 다시 열고, 기존 CAN 업데이트 0% 증상을 재현한다. 추측으로 버전 번호나
   보드 필드를 바꾼 CAN 파일을 추가로 만들 필요는 없다.
5. 화면 끄기도 확인하려면 **홈 화면** 좌상단(x<160, y<100)을 약 0.7초 이상 누른다.
   설정 화면의 홈 버튼은 이 패치의 대상이 아니다.
6. 2582 → OK 후 약 30초 기다린 다음 USB에서 t113.log, so.log, t113_diag.txt를 확인한다.
   증거 수집용 USB에는 실행할 목적이 없는 run.sh를 두지 않는다(2582가 실행할 수 있다).
7. PC에서 다음 명령으로 분석한다.

```powershell
py -3.12 -m mods.canbus_diagnostics log E:\t113.log
```

- refused + status: CAN 기기가 명시적으로 시작을 거절했다. 상태값과 버전 응답을
  근거로 기종/펌웨어/프로토콜을 대조한다.
- accepted: 시작은 수락했다. 이후 0%라면 0x11/0x12 등의 후속 응답을 조사한다.
  이것만으로 플래시 성공이라고 판단하지 않는다.
- 유효 프레임은 있지만 CAN 응답 없음: 시작 요청 송신/중계 경로와 기기 응답을 추가 확인한다.
- 프레임 자체 없음: t113_diag.txt의 logcat 및 USB 마운트 정보를 먼저 본다.
- so.log의 arm/fire/off/wake: 어느 단계까지 도달했는지 확인한다.
  off는 함수 반환을 뜻하며 패널이 실제로 꺼졌다는 증거는 아니다.

CAN 펌웨어가 0%에서 멈추는 문제가 해결됐다고 아직 주장할 수 없다.
현재까지 완료한 것은 기록 복원, 앱의 무음 거절 분기 재현, 진단 기능 및 검증된 앱 이미지 준비다.

## 재현 빌드

```powershell
py -3.12 -m mods.canbus_diagnostics stage C:\Shared\canbus-diag-20260923
```

위 경로가 이미 있으면 중단하므로 새 경로를 사용한다. tools/build_canbus_diag_vm.sh를
VM 공유 폴더로 복사하고 VM에서 실행한다(루프 마운트를 위한 sudo 필요).

```bash
sudo bash ~/Shared/build_canbus_diag_vm.sh ~/Shared/canbus-diag-20260923 ~/Shared/canbus-diag-20260923.sqfs
```

이 스크립트는 mktemp 경로에서 real mksquashfs로 빌드하고 Linux kernel의 read-only
loop mount 및 전체 파일 diff가 모두 성공해야 결과를 복사한다. 기존 출력을 덮어쓰지 않는다.

```powershell
py -3.12 -m zkfw wrap C:\Shared\canbus-diag-20260923.sqfs build\UI-canbus-diagnostics-20260923.img
```

wrap은 출력 경로를 덮어쓸 수 있으므로 재빌드에는 새 이름을 사용한다.
진단 로깅은 평상시 이미지에 상시 적용하지 않는다. 로그량·시간 오버헤드가 추가된다.
