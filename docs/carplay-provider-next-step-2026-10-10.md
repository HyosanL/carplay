# CarPlay 위치 공급자 조사 — r35 실기 이후

사용자는 빠른 실 적용을 요청했다. 조사 결과 콜백 포인터만 채우는 변경을 GPS 기능으로
배포할 수 없으며, 확인된 차량신호부터 사용하는 단계적 구현이 필요하다.

## 새 실기 근거

r35 로그는 식별 메시지 전송189bytes/반환0, 식별 응답, 위치 요청0xFFFA와
IDs1/2/3, mask7/raw-rate4를 포함한다. 시작 콜백은NULL, 위치 전송은 관측되지 않는다.
CarPlay 연결/영상 시작은 관측됐으므로 r34 회귀 이후 이 단계는 통과했다.
차량 RX에서는 속도/RPM/외기온도/주야간 앱 경로가 관측됐으나 좌표/절대방위/타각은 미식별.
이 기록만으로 GPS 하드웨어 없음이나 모든 비공개 경로 부재를 증명하지 않는다.

## 콜백 원인 추가 확인

원본 libiap.so SHA256 6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541.
Location module descriptor0x1f110의 create pointer0x1f11c는0x13ee0,
handler pointer0x1f124는0x13fa8이다. 생성자는28bytes를 할당하고
offset12(start),16(stop),20(user data)를0으로 초기화,24에는 parent를 보존한다.
시작 handler0x1407c는offset12를 읽고NULL이면 callback 호출 없이 복귀한다.
context getter0x13f88의 직접 분기 참조는handler와request parser 두 곳만 확인된다.
공개 export에서 location 공급자 등록 함수를 찾지 못했다.
간접 참조/비공개 setter가 없다는 완전한 증명은 아니다.

tools.audit_carplay_location_provider는 원본 생성자를 ARM/NEON 환경에서 실행해
이 구조를 확인하며 알 수 없는 library에서는 실패한다. 3개 시험 통과.
이는 오프라인 구조 검증이며 기기 공급자 설치/좌표전송 성공이 아니다.
이전의 '콜백 누락 수정점' 표현은 범위를 좁혀야 한다: NULL 자체는 확인됐지만
기존 GPS 공급자의 우연한 등록 실패인지, 원래 미구현인지 확인이 필요하다.

## 가장 빠른 실 적용 순서

1. 공급자 확보: 기존 앱/MCU의 좌표 수신 경로를 찾는다. 없으면 차량 GPS를
   앱 소프트웨어만으로 만들어낼 수 없으며 별도 실제 GNSS 공급원이 필요하다.
2. 확인된 속도부터: 원본 GUI 변환과 실제 단위/전후진/시간을 검증한다.
   아이폰은 이번 세션에서 독립 차량속도ID4를 요청하지 않았으므로 그냥 보내지 않는다.
3. 활성 Wi-Fi session의 광고/요청/transport ABI와 encoder를 확정하고,
   새 producer를 lifetime/start/stop/disconnect에 연결한다. Bluetooth 초기단계와 혼동하지 않는다.
4. 검증된 최신 신호만 요청 항목에 맞춰 전송한다. 좌표/방위/타각을 추정값으로 위장하지 않는다.
5. 실제 iPhone 수신·내비 활용을 확인한 뒤 발열/소모를 비교한다. GNSS OFF 보장 없음.

CAN0%는start UART9/9 이후 승인/거부0으로 계속 미해결. 포인터 변경이나 센서 광고 변경은
CAN 중계/부트로더 문제의 해결책이 아니다. MCU/CAN 강제우회/다운그레이드하지 않는다.
새 공급자가 없는 상태에서 no-op 콜백만 추가한 IMG는 개선판으로 배포하지 않는다.
현재 설치 기준은r35 유지. 앱/펌웨어 변경 없이 재현 가능한 audit와시험을 먼저 저장한다.
