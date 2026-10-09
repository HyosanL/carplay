# ID6 v5 r25 — 도장 색상 표현 / 중복 설정 제거 시험판

설정의 별도 ‘차량 색상 선택’ 항목 제거.
**차량 아이콘 선택 → 차량 목록 아래 팔레트** 하나로 차종과 색상 선택.
저장값 유지, 다음 앱 시작/재부팅 시 적용.

화이트가 실버처럼 보이던 곱셈 합성을 화이트 전용 명암 곡선으로 수정.
다른 색상도 도장색과 중성 반사를 분리. 원본 ID6 차량 그림/28차종 유지.
실제 자동차 도장의 정밀 재현이 아닌 2D 화면용 근사 표현이다.

로깅/화면 끄기/조도 전환 수정판이 아니다. 차종 변경 성공 피드백 유지.
색상 표현의 기기 승인 확인은 아직 필요하다.

- UI-ID6-r25.img: 설치용. 자동 flash 하지 않는다.
- .sha256 / manifest.json / ubuntu-build.log: 최종 파일 검증 근거.
- ID6-r25-previews.zip: gallery.html 및 실제 C 합성 색상 비교.
- ID6-r25-verified-tree.zip: PSdZData 없이 재패키징 가능한 검증 트리와 mask.

관련 pytest 및 native 선택/저장 검사, 전체 색상 명암 단조성 검사,
236개 실제 C 합성 결과 픽셀 검사. 검증 완료 수치는 verification.json 참조.
Linux mksquashfs → read-only kernel/full-tree diff → wrap → 전체 hash 검증.

소스: codex/id6-r25-release-20261009 / id6-v5-r25. main 변경 없음.
docs/HANDOFF.md와 docs/id6-r25-paint.md부터 읽는다.
