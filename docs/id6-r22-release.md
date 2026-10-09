# ID6 r22 — 차량 선택 저장/해상도별 홈 적용 수정

## 실기 피드백을 반영한 변경

- 선택값 저장 위치를 외부 저장소 `/mnt/extsd`에서 순정 설정이 사용하는 내부
  `/data/id6-vehicle.txt`로 변경. 임시파일 fsync → rename → 디렉터리 fsync.
  저장 실패와 메타데이터 동기화 실패는 완료 메시지 대신 명시적으로 표시한다.
- 기본 mainActivity 외에 별도로 등록된 15개 해상도별 main Activity의
  getAppName에도 저장된 차종의 FTU 선택을 연결한다. 원본 leaf 형태/문자열 포인터 검증.
  원래 layout/resolution 선택은 유지하고 helper 실패 시 원본으로 복귀한다.
- 기존 차량 선택은 외부 파일에서 자동 이관하지 않는다. r22 설치 후 차종을 다시 선택한다.
  저장 완료를 확인한 뒤 다음 앱 시작/재부팅 시 적용되는지 실기에서 확인한다.
- 차량은 slide item의 전체 그림이다. 고정 picture overlay를 다시 도입하지 않았다.

## 차량 색상 결정

사용자는 색상 선택이 복잡하거나 용량을 넘으면 회색만 유지하도록 허용했다.
확보한 F20 원본 홈 Hero는 회색 한 종류이며 같은 그림의 흰색 변형은 찾지 못했다.
28차종의 정상/선택 상태 그림을 색상별로 추가하면 작은 파티션 여유를 넘길 위험이 크다.
실시간 차체 영역 recolor는 마스크/이미지 디코딩/저장/SDK 갱신 경로를 추가해야 한다.
이번 판은 **28차종 원본 기본색 유지(F20은 회색), 색상 선택 기능 없음**으로 결정했다.
차체를 무작정 밝게 하거나 원본이라고 주장하는 재색상 파일을 추가하지 않는다.

## 유지/중단 범위

홈 카드 495×570, 간격 60px, 화살표 여백 중앙, OEM 배경 텍스처, 기존 앱 경로 유지.
사용자가 로깅 추가 개발 중단 요청. 기존 진단 코드/버튼은 보존하지만 성공을 주장하지 않는다.
화면 끄기 코드는 변경하지 않았으며 실제 탭 깨우기 성공도 이 버전의 검증 범위 밖이다.
조도 기반 주야간 즉시 전환은 여전히 미해결이다.

## 빌드/인수인계

`tools/build_id6_r19_vm.py`라는 호환 이름으로 r22를 빌드한다.
Ubuntu C harness, ARM helper, 관련 pytest, Linux mksquashfs xz/128KiB,
read-only kernel mount/full-tree diff, max 20,689,468 bytes wrap 및 최종 재추출
전체 hash 검증을 모두 통과한 IMG만 배포한다. 자동 flash 금지.
원본 cache/PSdZData/VM/비밀번호/실기 개인정보 로그는 릴리즈에 넣지 않는다.
검증 수치/해시는 `releases/id6-v5-r22/verification.json` 및 첨부 manifest를 따른다.
완료: IMG 20,533,820 bytes, 여유 155,648 bytes. 재추출 2,145파일 전체 hash 일치,
관련 pytest 195 passed 및 Ubuntu native C harness 성공. 실제 기기 성공은 미검증.
기존 r21은 그대로 보존, main 머지/force-push 하지 않는다.
