# ID6 v5 r24 — 차량 목록 아래 색상 팔레트 / 28차종 합성 시험판

설정 → 차량 아이콘 선택에서 차종을 고르고 **목록 아래 팔레트**에서 색상을 고른다.
별도 색상 탭 없음. 차종과 색상 저장 후 다음 앱 시작/재부팅 시 적용.
원본과 대표 BMW 색상9종, 기존28차종 모두 앱 내부2D 합성 지원.
실제 출고색의 정밀 재현이 아닌 화면용 근사 표현이다.

r23의 루트 배치 컨트롤을 기존 BBgWindow 내부로 옮기고 글자색을 명시했다.
차종 변경 성공 수정 유지. 팔레트 표시/터치와 색상 합성의 기기 검증은 아직 필요하다.
로깅/화면 끄기/조도 전환 수정판이 아니다.

- UI-ID6-r24.img: 설치용. 자동 flash 하지 않는다.
- .sha256 / manifest.json / ubuntu-build.log: 최종 파일 검증 근거.
- ID6-r24-previews.zip: gallery.html 및 실제 C 합성 색상 비교.
- ID6-r24-verified-tree.zip: PSdZData 없이 재패키징 가능한 검증 트리와 mask.

266개 회귀 테스트, native C 280개 선택 저장/재로딩 검사, 236개 합성 결과 픽셀 검사.
Linux mksquashfs → read-only kernel/full-tree diff → wrap → 재추출 전체 hash 검증 필수.
최종 수치는 verification.json 및 manifest 참조.

소스: codex/id6-r24-release-20261009 / id6-v5-r24.
docs/HANDOFF.md, docs/id6-r24-inline-palette.md부터 읽는다. main 변경 없음.
