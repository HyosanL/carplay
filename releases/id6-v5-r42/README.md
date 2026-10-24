# ID6 r42 — Bluetooth 초기 경로 격리 / iAP 종료 교착 수정 후보

r41에서 Bluetooth가 켜지지 않고 r31 복구 후 정상이라는 실차 보고를 반영했습니다.
이전 r35/r36 로그의 CarPlay 연결·영상 시작을 재확인하고 r36 이후 공용 iAP 변경을 비교했습니다.

- 다른 세션 종료에도 CarPlay 송신 잠금을 기다리던 r41 교착을 ARM 코드로 재현·수정.
- Bluetooth 초기 identity/wait/tick/free는 원래 경로로 통과. 같은 스레드의 동기 종료 교착도 수정.
- 기존 속도 전송과 실험 회전율 전송은 유지. r36로 되돌린 복구판이 아닙니다.
- r41 대비 **libiap.so만 변경**, UI 등2,152파일은 동일합니다. 설정/페어링/MCU/CAN은 바꾸지 않습니다.

설치 파일: **UI-ID6-r42-experimental.img**, 20,443,708bytes / 제한 대비245,760bytes 여유.
SHA256: `8c4d2fe65044c032d3dc48fdc8575fb8144e4a0add911515e87f9e128799f86d`.

관련 회귀1,427시험＋별도 speed-only28시험, Ubuntu native harness,
Linux read-only kernel mount/full-tree 및 최종 IMG2,153파일 해시 검증 통과.

**재현한 것은 코드의 교착입니다. 실차 r41 고장의 직접 원인 일치와 r42의 Bluetooth 복구는 미확인입니다.**
먼저 정차 상태에서 BT 스위치가 켜지는지와 CarPlay 연결만 확인하세요. 주행 시험은 그 이후입니다.
공장 초기화나 페어링 삭제는 필요하지 않습니다. 실패하면 정상 확인한 r31로 복귀하세요.
아이폰 GNSS 단절 여부/회전율 활용도 미검증이며 CAN0%/독립 조도 전환도 미해결입니다.

다른 PC/Codex: docs/HANDOFF.md → docs/id6-r42-bluetooth-bootstrap.md부터 읽으세요.
원본 기기 ZIP/휴대폰 정보/VM 비밀번호/VM 디스크는 첨부하지 않습니다. 자동 설치하지 않습니다.
