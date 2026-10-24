# ID6 r41 — 조향＋속도 추정 회전율 CarPlay 실험판

> **2026-10-24 사용 중단 권고:** 사용자가 Bluetooth OFF/켜기 불가를 보고했고 r31 복구 후 정상 확인.
> r41 공용 iAP 종료의 교착을 재현한 뒤 r42 수정 후보를 만들었습니다. r41 재설치 대신
> [r42 설명](https://github.com/HyosanL/carplay/releases/tag/id6-v5-r42)을 확인하세요. r42 실차 복구도 아직 미확인입니다.

사용자가 요청한 미교정 추정값 전송을 켠 **프리릴리스**입니다. 실차 보정·아이폰 활용 완료판이 아닙니다.

- r39 기반. UI 등2,151파일 동일, libiap/native helper만 변경.
- 기존 속도 전송 유지. 같은 세션에서 아이폰이 회전율(요청5)을 요청하면 최대5Hz PAGCD 전송.
- 조향＋속도로 계산한 평면 모델이며 실제 자이로 측정이 아닙니다. X/Y=0도 평면 가정입니다.
- 최신성/기어/세션/수치 범위 검사 및 고정 크기 회전율 진단 파일을 추가했습니다.
- 아이폰 GPS 단절 여부를 받지 못하므로 GPS 단절 때만 작동한다고 보장하지 않습니다.

설치 파일: **UI-ID6-r41-experimental.img** — 20,443,708bytes, 상한 대비245,760bytes 여유.
SHA256: `6e8e4e22409c5fdb695fee949093cce1df0ce1ead09cc5989067b07a2098f3da`.

Linux xz/128KiB SquashFS, 커널 읽기 전용 마운트/전체 비교, wrap 및 재추출2,153파일 해시 검증 완료.
관련 회귀1,417시험, 별도 speed-only ARM18시험, Ubuntu native 수집/홈UI harness 통과.
실제 차량에는 자동 설치하지 않았습니다. 아이폰 수신·티맵/카카오내비 활용은 미검증입니다.

설치 후 설정에서 **진단 시작 → CarPlay 연결 → 평소 경로 좌우 회전 → 정차 후 종료·USB 내보내기**.
운전 중 조작하지 마세요. USB의 ID6-DIAG-NATIVE ZIP을 보내면 요청/전송 시도·차단 원인을 확인할 수 있습니다.
새 `carplay-yaw.status`80byte와 `vehicle-yaw.bin`48byte는 고정 덮어쓰기이며 무제한 로그가 아닙니다.

방향 이상·연결 불능 발생 시 시험을 중단하고 [r39](https://github.com/HyosanL/carplay/releases/tag/id6-v5-r39)로 복귀하세요.
CAN 업데이트0% 및 조도 기반 주야간 즉시 전환은 해결되지 않았습니다. MCU/CAN firmware는 변경하지 않습니다.

다른 PC/Codex: 이 태그의 docs/HANDOFF.md → docs/id6-r41-yaw-experiment.md부터 읽으세요.
원시 차량 로그·접속 비밀번호·VM 디스크는 배포물에 포함하지 않습니다.
