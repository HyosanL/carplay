# 속도-only 식별 패킷 구현 — 2026-10-11

## 구현

`id6_speed_identification`을 ARM native sender에 추가했다.
기존 1D01 control packet을 검증하고 사본을 만든다. 직접 송신하지 않는다.
외부 공개 RE의 component22/sub-ID20 형식을 독립적인 bounded C 코드로 구현했다.
[근거: pinned DiPlay-CN identification source](https://github.com/serein-morii/DiPlay-CN/blob/d56473f387372b3c5401fda649fa4113ed35be43/shared/src/main/java/com/shilapi/xcertplay/transport/Iap2IdentificationClient.kt).
해당 공개 코드는 위치17/18과 속도20을 함께 사용한다. 여기서17/18을 제외한
속도-only 구성의 우리 기기/아이폰 호환성은 아직 검증하지 않았다. Apple 공식 규격 아님.

- 원래 이름/인증 관련 메시지/언어/전송 component 등은 그대로 보존.
- sent-list6에 FFFB, received-list7에 FFFA/FFFC를 누락 시 추가하고 중복 추가하지 않음.
- 새 component22에는 ID0(u16), 이름1(NUL), 속도20(empty)만 넣음.
- GPS17/18, heading/gyro, EV 등 다른 기능은 광고하지 않음.
- 기존 component22가 있으면 임의 교체하지 않고 거부.
- TLV 길이 오류/중복6·7/홀수 message list/헤더 오류/겹치는 버퍼/용량 초과는 거부.
- 최대512bytes. 변경 실패 시 output length0, 입력은 불변.
- 기존 proof 네 개(실제 runtime owner/속도단위/기어/wire format)를 확인하기
  전에는 광고 패킷 자체를 만들지 않는다. proof를 임의로31 또는15로 설정하지 않는다.

## 앱 삽입 위치와 제한

후보는 original1D01 build 완료 후 mode3 CP delegate22d0c로 보내기 전이다.
원래 identity와 다른 연결의 bootstrap identity를 바꾸지 않아야 한다.
원본 control context callback/lifetime 검증 및 같은 owner-thread 적용이 필수다.
해당 바이너리 hook은 아직 설치하지 않았다. 이 함수만으로 아이폰 요청4가 생기지 않는다.

original `SetHUIdentInfoData`6b44는 handle[0] 유무에 따라 저장 위치가 바뀐다:
parent 없음 → handle+e0/e4; parent 있음 → 내부39bc를 통해+148/14c 사본 저장.
이 raw buffer는 현재1D01 packet과 동일한 형식이라는 검증이 없으므로
새 control packet을 그 API에 임의로 넘기지 않았다. 주소만 보고 public setter로
모든 identity를 교체하는 방법을 택하지 않는다.

## 검증 / 산출물

- Ubuntu ASan/UBSan harness 통과, ARM unresolved/DT_NEEDED 없음.
- native/원본 iAP/CarPlay ABI/세션/CAN 관련137시험 통과.
- ARM 시험에서 중복 메시지 없이 생성, 원본 identity 보존, nested sub-ID20만 확인,
  잘못된 입력/미확인 proof/overflow/aliasing 차단 및 원본 SendiAPMessage copier 대조.
- 산출물: `build/carplay-speed-core-a0228dfa/libid6speed.so`.
- SHA256 `751dd04aedcd85c13c813e00d2f822c89defacb755f7d9e2f4f676c9ab1317f8`.
- 설치용 IMG 아님. 현재 r36 앱/UI/MCU/CAN 바이너리는 변경하지 않았다.

남은 실제 설치 조건은 owner-loop hook, 정상적인 속도·기어 공급원 연결,
식별 승인/요청4/FFFB 송신 결과 로그다. source proof 미확인 상태에서
지원 광고만 강제로 켜는 IMG를 배포하지 않는다. CAN0%/독립조도 미해결.
