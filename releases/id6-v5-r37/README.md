# ID6 v5 r37 — 차량 속도 CarPlay 연결 (실차 검증 후보)

설치 파일은 **UI-ID6-r37.img**. Ubuntu에서 xz128KiB SquashFS를 생성하고 read-only kernel/full-tree 및 최종2145파일 해시 검증을 통과했다. 자동 플래시는 하지 않았다.

- 크기20,410,940bytes / 제한20,689,468bytes / 여유278,528bytes.
- IMG SHA256: `83d9d294f8f267cc808a602fae76f474ea4abb25627297df9c5b21e759a39c95`.
- 차량 속도/기어 스냅샷→원본 CarPlay 스레드→속도 지원 광고→아이폰의 명시적 속도 요청→최대1Hz 송신 연결.
- 실제 P/R/D 확인 반영. 알 수 없는 기어, 오래된 값, 잘못된 세션·스레드, 요청 없는 상태는 송신 차단.
- GNSS 없어도 차량 속도 송신을 시도할 수 있다. **아이폰 수신/내비 활용/터널 내 속도 표시는 아직 실차 미검증**이다. 아이폰 GNSS를 끄는 기능이나 배터리 절감 보장이 아니다.
- 설정 진단 내보내기에 `carplay-speed.status` 추가: 광고·요청·송신 시도·콜백 반환·샘플 최신성 확인. 파일 크기는32bytes 고정.
- r36 대비libiap/native helper만 변경; UI와 나머지2143파일 동일. MCU/CAN 펌웨어 변경 없음.
- 보관 MCU/CAN에서 실제 GNSS fix/lost·연속 lux 공급원 미확인. **CAN0% 및 독립 조도 전환은 미해결**.

정차 후 진단 시작→CarPlay 연결→정상 동작 확인→평소 경로 주행→안전하게 정차 후 USB 내보내기. 운전 중 조작하지 않는다. CarPlay 불가/앱 재시작이 발생하면 주행 시험을 중단하고 r36으로 복귀한다.

소스/인수인계: `codex/id6-r37-release-20261011`, `docs/HANDOFF.md`, `docs/id6-r37-speed-integration.md`. main은 변경하지 않는다. 원본 실차 ZIP/개인 정보/접속 비밀번호는 포함하지 않는다.
