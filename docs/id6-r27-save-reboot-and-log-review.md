# ID6 r27 — 차량 저장/재부팅 버튼 및 첫 실기 RX 분석

## UI / 기기 변경

차량 아이콘 선택 화면의 BBgWindow 아래에 ‘저장 및 재부팅’(800080)을 추가.
명시적인 클릭(action22)에서만 현재 차종을 /data에 다시 저장하고 파일·디렉터리
fsync 성공 후 system("reboot")를 호출한다. 순정 RebootButton의 callback
0x2624f0 → system PLT 0xddc98 → 문자열 "reboot"와 동일한 비강제 명령이다.
선택 초기화 중 / 저장 실패 / 재부팅 API 없음에는 재부팅하지 않는다.
재부팅 명령 실패 때는 저장됐지만 재부팅 실패라는 안내를 표시한다.
테스트는 system을 mock한다. 개발 PC/Ubuntu/실기에서 자동 reboot하지 않았다.
색상 기능 제거와 원본 28차종 선택은 그대로 유지한다.

## 첨부 ID6-DIAG-NATIVE 검토

원본 ZIP 및 추출 로그는 ignored build/device-logs/ 아래 로컬 보관한다.
개인·기기 정보가 있을 수 있는 mounts/version/raw log는 GitHub에 올리지 않는다.
다음은 식별정보를 포함하지 않는 집계/판독 결과다.

- native STATUS의 2582는 공통 종료 action의 고정 문구다. 사용자 확인에 따라
  실제 수집은 설정의 진단 로그 시작 버튼으로 수행됐다. USB export 파일 존재 확인.
- RX 본문 153bytes / 이전 RX 2,862bytes. 합쳐서 59줄, 60개 완전한 프레임.
- 전체 시각 범위 24초. D0 56개, DE 4개. 모든 프레임이 2의 보수 체크섬으로 검증됨.
- D0의 반복 payload 형식은 43/5C/03 및 값10~14. 의미는 아직 확정하지 않는다.
- DE payload00/00 네 개는 CAN update ACK 정의인 10/04/STATUS와 다름.
- CAN 시작 승인/거절, 버전 및 진행 관련 응답은 발견되지 않았다.
- 8D 주야간 및 8B 관련 메시지는 없다. 화면 밝기 변경 값/앱 이벤트 로그도 없다.
- UART RX 존재는 확인됐으나 CAN update와 라이트/밝기 사건을 기록했다고
  확인할 수 없다. 해당 사건이 없었다거나 CAN 칩이 무응답이라고 단정 불가.
- USB에 최신/이전 RX만 남는 구조와 기록 순서, 포착되는 UART 경로 때문에
  캡처 누락 가능성이 있다. 기록 동안 두 실험을 수행했는지 사용자 확인 필요.
- 0% 원인은 이번 데이터로 확정할 수 없다. firmware 날짜/버전 때문이라거나
  강제 업데이트가 해결이라고 주장하지 않는다. CAN firmware는 변경하지 않음.

## PC 분석기 수정

기존 emu.frames 기본 decode는 MCE 송신 additive checksum만 지원해 실제
native RX를 0개로 잘못 판독했다. 기본값은 유지하고 twos-complement 옵션 추가.
canbus_diagnostics.analyze_rx에서 검증된 프레임 수를 기준으로 convention 선택.
프레임 validity, CAN refusal 및 daynight synthetic 테스트 추가. 기기 logging
루틴은 변경하지 않는다. logging 개발 중단 기록보다 ‘실제 RX export 수령’이 최신 사실.

## 빌드 및 재개

Linux mksquashfs xz/128KiB → kernel read-only/full-tree diff → wrap → 재추출 hash.
자동 flash 금지. 설치 후 버튼 재부팅 동작은 실기 확인 필요.
releases/id6-v5-r27/verification.json 및 manifest에 최종 수치 기록.
codex/id6-r27-release-20261009 또는 id6-v5-r27 태그에서 이어간다. main 변경 없음.
