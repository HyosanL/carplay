# r40 뒤로 카드 검토 초안

사용자가 r39 주황색 뒤로 화살표는 다른 카드의 그림과 어울리지 않는다고 피드백했다.
주황 glyph는 실제 ID6의 화면 가장자리 controller arrow이지만, 다른 카드의 금속 그림과 다른 성격이었다.

- 커뮤니티 원본 `home_icon_hicar_n.png`의 **금속 질감 굽은 뒤로 화살표**를 재사용했다. BMW 원본 ID6 카드 그림이라고 주장하지 않는다.
- 원본 425×620 atlas에서 (80,200,370,485)를 추출해 259×255로 축소. RGB 재색칠·AI 생성·확대 없음.
- 원래 카드의 어두운 사각 배경을 함께 붙이지 않도록 가장자리와 near-black alpha matte만 처리했다.
- 카드 제목/문구/크기/터치·조그·콜백은 r39 그대로. `HomePage/home_icon_hicar_n.png`, `_s.png` 두 파일만 교체한 초안이다.
- CarPlay/AA 바로가기의 기본 회색 / 누름·독립 조그 선택 빨강 동작과 내비 하위 메뉴 진입을 보존한다.
- 미리보기는 실제 초안 FTU/PNG의 정적 렌더다. 연결/선택 상태는 명시적인 fixture이며 기기 스크린샷이 아니다.

소스: `mods/id6_r40_ui.py`, 재생성: `python -m tools.preview_id6_r40 build/id6-r40-ui-review build/id6-r40-ui-preview`.
기존 r39 pack-tree를 복사해 back_cards만 적용한 초안에서 두 PNG 외 변경이 없는지 확인한다.
표시/터치/기능 및 설치 확인은 실기 검증과 별도다.

검증 결과: r39의 2,153파일과 비교해 추가/삭제 0, 위 두 PNG만 변경했다.
CAN 웹 대조/기존 coprocessor/차량 inventory/r38·r39 UI/r40 그림 관련 **636시험 통과**.
Windows의 오프라인 코드·리소스 검증이며 Linux IMG 검증이나 실제 기기 검증을 대신하지 않는다.

**이번 초안은 새 설치 IMG나 릴리스가 아니다. 공개된 r39 IMG는 이전 주황 glyph를 포함한다.**
