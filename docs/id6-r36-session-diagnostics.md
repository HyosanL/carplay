# r36 — 실제 CarPlay 세션 구분에 필요한 최소 진단

Linux 설치용 IMG 생성·검증 완료. `build/id6-r36-20261010-152330-dfbdfe/UI-ID6-r36.img`.
20,406,844bytes, 제한 대비282,624bytes 여유. SHA2560c9132da...9483c7.
r35 대비 변경 파일은 lib/libiap.so와lib/libid6native.so 두 개뿐이며 UI와 나머지2143파일은 동일하다.
물리 기기 설치/연결/아이폰 데이터 활용은 미검증이다.

## 배경 / 아직 해결되지 않은 부분

r35는 location 요청IDs1/2/3과 NULL start callback을 관측했다. 기존 metadata로는
그 요청이 활성 무선 세션인지, 초기 연결 단계의 요청인지 구분할 근거가 부족하다.
원본 sender/TLV/delegate 실행 검증은 완료했지만 활성 session/위치 문장 의미/producer 수명과
동시성/속도 방향·단위/아이폰 활용은 미확인이다.

이번 후보는 **필요한 metadata 추가**이며 실제 센서 송신 기능을 활성화하지 않는다.
일반 UI, 모델 선택, 밝기/화면끄기, MCU/CAN, 업데이트 handshake/승인 조건은 유지한다.

## 추가 probe

원본 libiap SHA `6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541`.

| Tag / 주소 | 기록하는 값 | 주의 |
|---|---|---|
| 19 /65cc | config+110hex raw mode(0~4만, 그 외255), delegate 유무 | enum 의미 미확정 |
| 20 /14064 | location parent+20hex session byte, parent+48hex callback 유무 | parent NULL이면255/false. Wi-Fi 자동 판정 금지 |
| 21 /6880 | Start 객체+e8hex mode와+echex delegate 유무 | 시작 전 등록 상태 |
| 22 /6ec4 | Destroy 객체의 같은 값 | 원본 NULL 검사 이후만 접근 |
| 23 /109a0 | 식별/location control message ID와 sender session byte | 다른 제어 메시지는 수집 제외 |

location parent는 원본 factory13ee0가 offset24에 저장하며 module create dispatcher
fd38/fd3c가 control context를 전달하는 경로를 확인했다.
태그는 LCP1 16byte record 형식을 유지한다. 포인터 값은 출력하지 않는다.
raw mode를 시간/위치/transport 이름으로 해석하거나 callback 반환0을 송신 성공으로 간주하지 않는다.

## 보존 / 자원 제한

- 계측OFF에서는 log export 파일을 열어 생성하지 않는다. 기존 capture gate와 lock/errno 보존 유지.
- location1024, route256, **session128 별도 quota**. 최대1408record=22KiB/process/capture.
- 새 capture token은 세 count를 초기화한다. 기존 capture600초/USB 보존 제한 유지.
- 모든 새 site의 원본 명령/레지스터/flags/SP/LR 복귀를 비교한다.
- 계측OFF 전체 sender 호출 bytes/인수/반환이 원본과 동일함을 확인한다.
- session_trace=False면 r35 libiap SHA4231fca...를 정확히 재현한다.

## 시험 / 패키징

새 session probe22+전체sender1시험과 앞선 ABI/route 시험을 포함한다.
빌드 전에 기존120시험, 새 관련70시험을 실행한다. Ubuntu native export/wake harness,
ARM helper 빌드, 기존379시험, 실제 Linux mksquashfs(xz128KiB), read-only kernel/full-tree,
zkfw wrap / 최종 IMG 모든 파일 hash 비교가 모두 성공해야 배포한다.
실기 성공이나 배터리 절감 보장과 패키징 성공은 다르다.
최종 수치와 해시는 releases/id6-v5-r36/verification.json을 참조한다.

수집 순서는 release README 참조. 먼저 진단 시작 후 연결해야 생성/시작 이벤트를 담을 수 있다.
raw ZIP은 local ignored build/device-logs에만 보관하며 공개 업로드하지 않는다.
