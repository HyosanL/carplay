# r37 — 차량 속도 CarPlay 앱 연결

진단만 추가한 버전이 아니다. r36 UI를 유지하고 **검증된 차량 속도 공급자, IPC, 원본 CarPlay 스레드, 지원 광고, 요청/중지 및 실제 송신 콜백**을 연결한 설치 후보다. 아이폰/내비가 받았다는 실차 증거는 아직 없다.

## 경로

1. `mods/native_id6.c`: 원래 앱이 받은 채널5의 AA55 프레임을 길이/체크섬 검증. `D0/4355` km/h와 `D0/4354` 기어만 읽는다. UART를 별도로 열거나 명령을 보내지 않는다. 진단 시작 여부와 무관하게 동작한다.
2. `/tmp/id6-vehicle-speed.bin`: 원자 교체하는32byte 스냅샷. 최대10Hz, 속도/기어/시각/sequence만 기록한다. 파일이 계속 커지지 않는다.
3. `mods/carplay_speed_runtime.c`: `libiap.so`에 import 없는 ARM PIC로 삽입. 확인된 mode3/부모 객체/전송 콜백 및 원래 owner TID에만 연결한다.
4. 원본 `1D01` identity의 기존 항목을 보존하고 component22/sub20 차량 속도와 관련 message 지원 목록만 추가한다. GPS17/18은 광고하지 않는다. 구조가 예상과 다르면 원본 identity를 그대로 보낸다.
5. 같은 세션에서 아이폰이 `FFFA` parameter4를 명시적으로 요청해야 전송한다. 기존1/2/3 요청만으로는 허용하지 않는다. `FFFC`/disconnect/reconnect에서 권한과 버퍼를 초기화한다.
6. 기존 owner-loop에서 고정 스냅샷을 읽고 `PASCD`를 `FFFB`에 넣어 원래5인수 transport로 보낸다. 대기 중에도 요청된 세션만250ms timed wait로 owner-loop를 깨운다. 별도 작업 스레드가 CarPlay 객체를 호출하지 않는다.

P/R/D 매핑은 사용자 실차 확인에 따른34/32/33이다. N 등 미확인 기어,2초보다 오래된 샘플, 잘못된 프레임, 잘못된 스레드/객체, 요청 없는 세션에서는 전송하지 않는다. 속도는0..255km/h를 m/s로 변환하며 최대1Hz, 최대16샘플/512byte로 제한한다. GNSS 좌표·방향·타각·조도를 만들어 넣지 않는다.

`carplay_speed_sender.h`의 과거 owner adapter 주석은 코어 개발 시점 기록이다. r37 설치 entrypoint는 `carplay_speed_runtime.c`/`carplay_speed_patch.py`이며 그 adapter를 설치하는 방식이 아니다. wire 형식은 공개 역공학 자료 기반 후보이며 Apple 인증을 뜻하지 않는다.

## 진단/판정

설정의 진단 시작/종료 기능을 사용한다.2580 사용을 전제하지 않는다. 종료/USB 내보내기에 `carplay-speed.status` 고정32byte 파일을 추가했다. 기존 session/location/route/CAN 메타데이터도 유지한다.

```
py -3.12 -m tools.analyze_carplay_speed_status PATH/TO/carplay-speed.status
```

광고 여부, 아이폰 속도 요청 여부, 이번 세션 송신 횟수, 마지막 결과/원시 콜백 반환, 스냅샷 나이/sequence를 구분한다. 콜백이 성공하거나 요청이 들어왔다고 휴대폰 수신·Tmap/Kakao 속도 표시까지 증명되지는 않는다. 상태 파일은 overwrite32bytes로 크기가 제한된다. 재연결 시 송신 카운터를 새로 시작하므로 각 단계별 내보내기가 유용하다.

설치 후 정차 상태에서 진단 시작 → CarPlay 연결 → 정상 속도 표시 확인 → 평소 경로 주행(가능하면 터널 포함) → 안전하게 정차 후 USB 내보내기 순서로 확인한다. 운전 중 조작하지 않는다. 연결 불가나 앱 재시작 시 주행 시험을 중단하고 r36으로 복귀한다. 터널 내 내비 속도 표시는 아직 보장하지 않으며 아이폰 GNSS를 끄는 기능도 아니다.

## 빌드 / 다른 PC

- 브랜치 `codex/id6-r37-release-20261011`, 릴리스 `id6-v5-r37` (prerelease).
- `python -m tools.bootstrap_workspace`, `pip install -e '.[dev]'`, `pip install -r requirements-dev.txt`.
- 보관 원본/PSdZ 리소스가 없으면 릴리스 verified-tree ZIP과 manifest로 패키징을 이어갈 수 있다. 큰 원본 덤프/실차 ZIP은 공개하지 않는다.
- 재빌드: `py -3.12 -m tools.build_id6_r19_vm --help` 및 `tools.build_carplay_runtime` 참조. VM 접속 정보는 환경변수로만 공급, 저장/커밋 금지.
- Linux `mksquashfs` xz128KiB → read-only kernel mount/full-tree diff → `zkfw wrap` → 최종2145파일 재추출 SHA 검증. Windows pack 우회 금지.
- 변경 파일은 `lib/libiap.so`, `lib/libid6native.so`만. 나머지2143파일과 ID6 UI는 r36 동일.
- 보관 MCU/CAN GNSS·조도 조사273시험, 송신/실제 ARM hook18시험, 상태 decoder6시험을 포함한 관련 회귀428시험 및 Linux native harness 통과. 코어/런타임 시험은 r37에 삽입한 같은 Ubuntu runtime.so를 사용했다. 기기 설치/아이폰 활용은 미검증.

CAN 업데이트0%, 독립 조도 주야간 전환은 미해결이며 이번 릴리스의 변경 대상이 아니다.
