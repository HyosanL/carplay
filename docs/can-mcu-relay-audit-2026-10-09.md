# CAN 업데이트 MCU 중계 / 링크 주소 재검증

2026-10-09. 최신 r29 실기: UART 요청 성공, CAN 시작 승인 없음.
MCU/CAN flash는 수행하지 않았다. 사용자 라벨 확인 불가 상태 유지.
후속 r30은 앱의 수동 관찰 요약만 추가한다. 상세: id6-r30-can-response-and-summary.md.

## 새로 발견한 주소 오류

2024 보관 MCE payload의 물리 링크 시작은 MCU 0x08004000, CAN 0x08002000이다.
과거 Stm32Core.load_mce와 노트/패치의 BASE=0x08000000은 이 두 payload의
파일 offset을 주소로 취급했다. 근거:

- MCU reset vector0x08004189 → payload offset0x188: ldr r0,[pc,#0x18]; blx r0.
- CAN reset vector0x08002169 → payload offset0x168: 같은 시작 시퀀스.
- 올바른 MCU literal0x0800a98b → offset0x698b: AA55 0003 50 01 AC.
  잘못된 base로 읽으면 관계없는0xa98b data를 읽어 중계 패킷 해석이 틀어진다.

파일 offset에서 확인한 opcode/비교 의미가 모두 폐기되는 것은 아니다.
그러나 절대주소 literal/BL/branch destination/부트 실행 검증은 반드시 새 base를 적용해야 한다.
기존 STM32 emulator 기본 매핑은 역사 시험의 호환성 때문에 이번에 바꾸지 않았다.
새 tools.audit_can_mcu_relay는 base를 명시하고 vector/reset signature를 검사한다.
historical mods/patch_canbus.py는 잘못된 절대주소 branch를 포함하므로 생성 실행을 차단했다.
기존 파일은 삭제하지 않았으나 build/mce-origdate 및 mce-newdate 후보는 flash하지 않는다.
이번 작업으로 CAN 조도 패치가 검증됐다고 주장하지 않는다.

## 오프라인 실행으로 확인한 중계

보관 파일 references/old version 20241107BM113.zip:

- MCU MCE SHA25600ce2ad38270d007a2d200a8d88f7671dbdf1eee2df8d2ec790702dba4b9f298.
- CAN MCE SHA25600b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e.
- 두 MCE 길이 및 additive payload checksum 검사 성공.

MCU payload handler0x08004f3e..0x08004f60:

1. payload[0]==0x10, payload[1]==4 검사.
2. payload[2]==0이면 UART queue0x0800a1a4에7bytes 전달:
   AA55 0003 50 01 AC.
3. payload[2]!=0이면 AA55 0003 50 02 AB.
4. selector3은 이 중계 경로를 통과하지 않음.
5. queue의 peripheral base literal은0x40004800(USART3).

최신 앱→MCU 요청 AA55 0005 4C 10 04 00 9B와
MCU→CAN 명령 AA55 0003 50 01 AC는 다른 링크/메시지다.
두 짧은 명령의 checksum은 type/payload 합의 2의 보수다.
지금 앱 UART에50/01을 직접 쏘는 것으로 같은 효과라고 가정하지 않는다.

CAN application RX payload 경로0x0800620a:

- type0x50, payload01 검사 후 busy delay.
- flash0x08001800에A5 00 00 00 표시 기록.
- peripheral/interrupt 정리 및 재시작 경로 후0x08006264 무한 대기.
- 해당 표시 주소는 CAN application 시작0x08002000보다 아래에 있다.
  bootloader 하위 영역은 보관된 application MCE에 없다.
  따라서 업데이트 승인/재시작 후 수신 처리를 이 MCE만으로 완전히 분석할 수 없다.

실행 시험은 진짜 selector/constant-load 코드를 사용하고 UART queue 또는
flash/IRQ/reset 함수만 수동 mock했다. 전체 RX parser/checksum, 부트로더 및
실제 물리 송신은 실행하지 않았다. 외부 장치 I/O 없음, unmodelled MMIO0.

## 실기 0%의 의미와 남은 구간

보관 MCU 응답 변환 코드0x080069f8을 추가 실행해 확인했다:

- 내부 E0/01 → 앱 DE/10/04/00(승인).
- 내부 E0/00 → 앱 DE/10/04/01(거절).
- 이 분기에서 E0/02 및 기타 값은 시작 응답으로 변환되지 않는다.
- 앱 출력 builder0x080057f8은 AA55 및 2의 보수 checksum을 구성한다.

이 시험은 수신 버퍼를 주입하고 실제 변환 분기를 실행하며 출력 builder를 mock한다.
스케줄러/전체 parser/물리 UART/설치된 MCU 실행 또는 CAN 부트로더 응답을 증명하지 않는다.

실기 r29에서는 시작요청9/9 write 두 회, DE00/00 일곱 회,
DE10/04/STATUS 시작승인은 없다. 현재 앱의 STATUS 검사를 우회할 문제가 아니다.
가능한 미확인 구간은 현재 MCU의 중계 구현/연결/명령 전달,
CAN application의 진입 처리, CAN bootloader의 진입·승인·호환성이다.
현재 MCU0_00_94는 보관 MCUv18과 같다고 가정할 수 없다.
CAN 표시hd44와 보관 CAN 빌드 문자열 차이만으로 모델 오류를 확정하지 않는다.

이 다음 구간을 구별하려면 다음 중 하나가 필요하다:

- 판매자가 현재 MCU0_00_94 + CAN hd44 조합용 파일/정확한 CAN 업데이트 진입 절차 제공.
- 현재 MCU application 및 CAN bootloader dump 제공(배선/분해를 사용자에게 요구하지 않음).
- 전문 장비로 MCU↔CAN USART3 내부 링크 수동 계측. 현재 앱 로그는 이 링크를 볼 수 없다.

앱에서 반복 요청 횟수를 늘리거나 승인 없이 블록을 보내는 것은 이 구간을
해결한다는 근거가 없다. 원본 MCU downgrade/bootloader erase는 복구수단도
확인되지 않았으므로 진행하지 않는다. 임의 reset/GPIO/전원 명령도 전송하지 않는다.

판매자 전달용(아직 발송하지 않음):

> MCU 표시0_00_94, CAN 표시can-bm-00-bm113-hd44.
> 판매자 원본d4500a_08/version20/board138 파일 검사 통과.
> 앱 UART AA55 0005 4C 10 04 00 9B 요청9/9 성공, 재시도에도
> DE10/04 시작승인이 없음. 보관2024 MCU는 해당 요청을
> USART3의AA55 0003 50 01 AC로 중계합니다.
> 현재 MCU에서 동일 중계를 지원하는지, CAN bootloader 진입에 별도 절차가
> 필요한지, 해당 조합용 최신 MCU/CAN firmware를 확인해 주세요.

## 재현

py -3 -m tools.audit_can_mcu_relay

py -3 -m pytest tests/test_can_mcu_relay.py tests/test_can_handshake_ota.py -q

중계/응답변환/생성차단6시험 통과. 구형 앱 비교/서버 안전 probe/로그 분석 포함52시험 통과.
기기 문제 해결 증거가 아닌 오프라인 코드 증거다.
조도 즉시 전환도 아직 미해결. 올바른 base에 의한 원시 조도 처리 재조사가 필요하며
0x32E 의미/임계값2/4를 실기 확인 없이 적용하지 않는다.
