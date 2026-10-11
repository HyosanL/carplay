# CarPlay 객체 연결 및 원본 복사 경로 — 2026-10-11

## 구현 범위

`mods/carplay_speed_sender.c/.h`에 CarPlay owner lifecycle adapter를 추가했다.
ready/request/sample/tick/close를 하나의 event-thread token으로 제한한다.
thread token은 호출부가 실제 pthread_self로 읽어야 한다. token 인수만으로
실제 스레드 실행을 증명하지 않는다. 다른 스레드의 호출은 상태 변경/전송 없이 거부한다.
실제 owner loop hook/IPC/source 연결은 아직 바이너리에 설치하지 않았다.

- ready는 유효한 CarPlay object/API/세션과 기존 5개 proof가 모두 있어야 bind.
- API는 `SendiAPMessage(CarPlay object, packet, length)`. bootstrap iAP handle과 혼동 금지.
- 같은 세션의 요청4가 없으면 송신하지 않음. 요청1/2/3에 속도를 위장하지 않음.
- close는 callback/object/request/sample을 제거. 재연결 시 generation 변경.
- 요청/시도/오류 count만 메모리에 유지; 포인터/위치/개인정보를 출력하지 않음.
- 새 구조화 sender 로그 export/실제 app 삽입/새 IMG는 이번 변경에 없음.

## 원본 경로의 새로운 실행 근거

pinned app SHA e4387a068fb138d05d150ae893db044797b9fe7a6e0b58db014dcddce5d6e95f,
libcarplay SHA df09c9150d14ed85e1207b71fbaa5a65dd5805e5a8823f88e143d61711ec87fd.

1. app ReceiveIAPTransportReady `22a48`을 원본 ARM 실행:
   config+40hex=3, config+118hex=delegate22d0c, CP global462cc+4에 handle 저장.
   `462d4` 기반 bootstrap 객체와 별개다. mode3가 모든 상황에서 WiFi라는 뜻은 아니다.
2. 원본 delegate22d0c는 global462cc→CarPlay object→PLT1365c `SendiAPMessage`로
   packet/length를 보낸다. object가 없으면 -1.
3. libcarplay88110→9fb5c→11484→14790는 r1/r2를 별도 data storage에 memcpy한다.
   원본 constructor를 실행하고 원본 source를 덮어쓴 후에도 queue payload가 동일했다.
4. 기존 `carplay_queue_fixture`는11484를 상수 반환으로 mock해 payload를 버렸다.
   그래서 "다른 buffer도 같은 queue이므로 버퍼를 무시한다"는 이전 결론은 잘못됐다.
   legacy fixture는 그 오류를 재현하는 시험으로만 유지한다.
5. 원본 allocation 실패 시 null data object를 queue boundary로 넘기는 경로도 관측.
   API 반환0만으로 복사/폰 수신 성공을 단정하면 안 된다.
6. 원본 app Create 실패 후에도 Start(NULL) boundary를 호출한다.
   새 adapter는 NULL object/API를 거부한다. 원본 app behavior를 바꾸지는 않았다.

각 original 함수를 별도 emulator에서 실행하며 allocator/queue/외부 API는 mock이다.
전체 기기 세션을 end-to-end 실행했다는 의미가 아니다. queue 내부 retain/release,
socket 전송, live owner 이벤트 스레드, 아이폰의 활용은 확인하지 못했다.

## 새 r36 ZIP의 판단

수집 상태 r36 metadata, 약186.787초. raw ZIP은 공개 저장소에 복사하지 않는다.
CAN 요청2, app UART9/9 두 회, 유효RX1234, 승인/거절0, drop/truncate0.
CarPlay 위치 요청1/2/3, mode3/delegate 존재, start callback NULL, 속도 요청4 없음.
이는 위 mode3 CP object 경로와 일치하는 단서이며 주소/스레드 live 검증은 아니다.
속도 raw0..62, RPM750..2239. 미식별D0/4c41 항목은 타각/GPS로 명명하지 않는다.
daynight8d00 한 회, SDK100 한 종류라 전환 지연/독립조도 판단 불가.

## 설치 전에 남은 연결 작업

1. original owner/event-loop에서 ready/close 수명과 live callback을 연결.
2. original identification builder에 속도-only component22/sub-ID20 삽입 위치 확정.
   현재 지원하지 않는 좌표/GPS를 광고하지 않음.
3. 속도 단위/실제 기어·전후진 공급원 확인 후 owner-thread sample 전달.
   '?'를 D로 치환하거나 RPM/unknown payload를 기어로 사용하지 않음.
4. owner-thread request/tick과 bounded sender 결과로그 연결.
5. 전체 원본 회귀 및 Linux IMG verification 후 사용자 설치 후보 제작.

현재 앱 후킹/지원 광고가 없으므로 설치용 개선 IMG를 만들었다고 주장하지 않는다.
CAN0%와 조도 전환은 해결되지 않았다. 추가 실차 로그보다 위 연결 작업이 우선이다.

## 검증 결과

- Ubuntu gcc ASan/UBSan native lifecycle harness 통과.
- ARM freestanding shared library undefined/DT_NEEDED 없음.
- 빌드의 ARM/원본 ABI/기존 회귀119시험 통과.
- 원본 queue/세션/속도/차량/CAN 확대 회귀237시험 통과.
- 새 ARM owner 시험: 다른 스레드 차단, original encoder 패킷을 모의
  SendiAPMessage로 전달, 원본 copier와 비교, disconnect/reconnect/옛 generation 거부.
- 빌드: `build/carplay-speed-core-f9749ec5/libid6speed.so`.
  SHA256 `d94ad43a8e04363ea581fb2492e665f88a1ca6ca05280ebd2b6b8837e0a047fb`.
- 이 `.so`는 설치용 IMG가 아니며 원본 앱에 자동 설치하지 않았다.
