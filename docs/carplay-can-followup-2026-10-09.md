# CarPlay 주행 로그 및 GPS 명령 해석 정정

2026-10-09. 사용자 CarPlay 연결 후 약10m 주행·스티어링 회전 보고.
원문/식별자/좌표는 ignored build/device-logs/에만 보관한다.

## 이번 실기

- 63초,1655events,channel5 정상305프레임. checksum오류/partial/누락/잘림0.
- 무선 CarPlay link establish,1920x720 video start 및 foreground/background 확인.
- 속도D0/43/55 payload0..7,RPM D0/43/5C 변화 확인.
- D0/11/00..03 및 D0/4C/41 변화는 의미 미확정. 회전했다는 사실만으로 타각이라 하지 않는다.
- 새 세션 CAN 업데이트 요청0회. 직전 세션2회 write9/9,시작 승인/거절0.
- CarPlay 연결은 확인됐지만 좌표/차체 방위/타각의 아이폰 전달은 미검증.

## 중요한 정정: type14는 보관 MCU에서 안내음 제어

앱0x285df0은 event9/10 및 r1==3에서 GPS START/STOP 문구를 출력하며
조건에 따라 channel5/type14 payload01/00을 보낸다.
기존 문서와 설명에서 이를 GNSS 요청으로 분류했지만 실제 의미는 확인되지 않았었다.

보관 MCU 링크0x08004000의0x08004cbc 분기(type14)를 실제 Thumb 실행했다.
0x08005024 literal의 AUX모드 flag와 payload값으로 다음 경로가 실행된다:

- AUX1/payload1: nav voice play on in aux mode!
- AUX1/payload0: nav voice play off in aux mode!
- AUX0/payload1: nav voice play not aux mode!
- AUX0/payload0: nav voice end not aux mode!

출력함수/GPIO/보조함수만 passive mock,원래 selector와 분기/문자열 계산을 실행했다.
tools.audit_carplay_navigation_audio 및4개 regression tests로 재현.
이것은 보관 MCU의 의미이며 설치된 MCU와 같다고 보장하지 않는다.
그러나 GPS문구만으로 type14를 GNSS enable로 강제할 근거는 없으며 전송하지 않는다.
PC 분석기의 기존 gps_start_requests/gps_stop_requests 필드는 호환용 legacy문구 횟수다.
legacy_gps_marker_semantics_verified=false와 정정 주석을 추가했다.

## 남은 경로

libiap.so 위치 module의0x14010..0x140b8은 message0xFFFA/0xFFFC를 분기하고
등록된 시작/종료 function pointer를 호출한다.0x140ec 부근 payloadparser는
sentence mask/update rate 상태를 만든다. 이는 코드 존재이며 실기 전달 증거는 아니다.
CreateiAP2 호출부와 등록 callback에서 CarPlay 위치 request가 상위 middleware로
전달되는지,feed API가 있는지를 추가로 추적해야 한다. APP 로그는 전부를 계측하지 않는다.
libcarplay SendiAPMessage export만으로 메시지 포맷/호출 계약을 확정하지 않는다.
차량 좌표/타각이라고 확인하지 않은 D0값을 이 API에 주입하지 않는다.

추가: iAP2 실제 생성 호출부는 GUI 라이브러리가 아니라 bin/lylinkapp에서 발견됐다.
이 executable은 PT_LOAD base0x10000이며 라이브러리용 Elf의0기준 reader로 읽지 않는다.
pyelftools .rel.plt/.plt 및 .text disassembly로 CreateiAP2 호출을0x22ba4,
0x265e4 등에서 확인했다.0x264f8은 SetiAPLogOutputFunc 호출이다.
따라서 현재 GUI APP 로그만으로 해당 프로세스의 위치 요청이 없다고 결론내리지 않는다.
해당 callback 구조/출력 destination/IPC 및 살아있는 프로세스 로그 수집 여부를
추가 검증해야 한다. 이 주소는 바이너리 linked address로 GUI후크 주소가 아니다.

MCU 업데이트 시작중계와 CAN application 진입표시/응답변환은 기존 감사로 확인됐지만
CAN bootloader 하위 영역은 MCE에 없고 현재 MCU0_00_94 이미지도 확보하지 못했다.
현재 자료로 더 정적분석할 수는 있으나 내부 선로/설치본 없이0%의 최종원인 확정은 불가.
요청을 반복하거나 승인없이 firmware블록을 보내지 않는다.

이번 작업은 PC 분석/정정 문서/시험만. 앱/MCU/CAN 펌웨어와 IMG는 변경하지 않았다.
UI/화면끄기/밝기 유지. CAN0%와 조도 기반 전환은 미해결.
