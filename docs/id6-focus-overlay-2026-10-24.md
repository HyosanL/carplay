# 사진의 조그 테두리 어긋남 수정 — UI 검토본

> 후속 [r43 설치 시험판](id6-r43-bt-power-trial.md)에 본 수정과 별도 설정 빈 블록 수정30개를 통합했다.
> 이 문서는 그 이전의 UI 단독 검토 과정이며 아래 'IMG 없음'은 당시 범위다. 실기 UI 검증은 아직 미완료다.

사용자가 보낸 내비 하위 메뉴 사진처럼 빨간 선택 테두리가 제목 띠 위로 뜨거나 옆 카드까지
걸치는 문제를 대상으로 한다. BT 전원 스위치 불능은 별도 미해결이다.

## 수정

- 라디오 그룹의 ID/순서/콜백은 유지하고 기존 테두리 그림만 투명하게 만든다.
- 실제 선택 프레임은 새 루트 컨트롤 ID800053 하나가 그린다. touchable=false,
  화면 끄기의 검정 레이어 아래에 배치하므로 조작이나 blank를 가리지 않는다.
- ARM checked-hook에서 `{activity, 요청 checkedID}`를 native action45로 직접 전달한다.
  내부 RadioButton을 독립 ZKBase 컨트롤로 검색해 재배치해야 한다는 가정을 제거한다.
- 활성 슬라이드 좌표와 홈3열/하위4열 규격으로 카드 제목 좌표를 계산한다.
  홈은495×62, 하위는420×62(1920×720 논리 화면). 하위 메뉴의 없는 네 번째 항목,
  별도 연결 바로가기 선택, 화면 blank, 비선택 상태에서는 프레임을 숨긴다.
- 터치 진입 시 즉시 취소하고, 주기 갱신으로 옛 테두리를 되살리지 않는다.
  화면 복귀 후에도 조그 선택이 들어오기 전에는 표시하지 않는다.
- 이전 r38/r39 builder의 기본 출력은 유지한다. 새 `focus_overlay=True` 옵션과
  `mods/id6_focus_ui.py` 적용을 한 쌍으로 사용해야 한다.

부모 기준 좌표/배경 그림 확대 규약은 FlyThings 공식 설명과 원본 ARM 사용처를 참고했다:
[공통 속성](https://docs.flythings.cn/zh-hans/ctrl_common.html),
[버튼 배경](https://docs.flythings.cn/en/button.html).
프레임 교체는 확인되지 않은 SDK 내부 자료구조에 의존하지 않기 위한 수정이며,
실기 실패 원인을 정확히 한 함수로 재현했다고 주장하지 않는다.

## 검증 결과

- 관련 ARM/FTU318시험 + native/기존 메뉴/BT 전원206시험 = **524 passed**.
- Ubuntu: 새 root-focus C harness, 기존 home UI harness, 기존 log/export/wake harness 통과.
- 새 harness는 내부 라디오 ID를 등록하지 않은 상태에서도 동작하며, 1280/1920/2400 폭,
  메뉴별 모든 ID, 없는 항목, shortcut/blank/터치 취소/복귀를 검사한다.
- native helper ARM 빌드 통과. 이전 옵션의 GUI가 보관 r42 SHA를 그대로 재현함도 확인했다.
- 총2,153파일 중 main FTU464개와 GUI/helper 두 파일만 변경.
  `libiap.so`, BT FTU/daemon, MCU/CAN 파일은 바이트 동일. 원본 BT 코드 영역도 동일하다.
- C harness가 출력한 실제 프레임 좌표를 사용해 리소스 미리보기를 생성·육안 확인했다.
  시뮬레이터가 임의로 정상 위치에 테두리를 그린 것만으로 검증을 대체하지 않았다.

최종 로컬 검토본:

`build/id6-focus-review-20261024-120312-6a61cb/`

- `gallery.html`, `focus-overview.jpg`, 화면별PNG
- `pack-tree/`, `verification.json`, `ubuntu-ui-build.log`
- GUI SHA: `048d486e91f42b39704cb94f8f98d2011471c8831d77d6a41ec41a581d291630`
- helper SHA: `b7fce27e101fb8e7819c9907d631ae71aa0263194d956e675660b30ade59f53f`

재현: 기존 VM이 준비된 상태에서 `python -m tools.prepare_id6_focus_candidate`.
암호는 환경 입력만 사용하고 파일/레포에는 저장하지 않는다.

**실제 장치의 조그·터치 검증은 미완료다.** BT 불능이 해결되지 않은 r42를 검토용 기준으로만
사용했으며, 이번 작업에서 설치용 IMG나 GitHub 릴리스를 만들거나 기기에 쓰지 않았다.
통합 설치판으로 전달할 때는 별도 Linux SquashFS/커널 마운트/전체 해시 검증이 필요하다.
