# ID6 v5 r26 — 색상 합성 제거 / ID6 원본 차량 그림

색상 입히기 기능을 제거했다. 차량 선택 화면에는 28차종 선택만 남는다.
차종 저장은 유지하며 다음 앱 시작/재부팅 시 원본 차량 그림 적용.
예전 색상 설정은 무시하므로 공장 초기화가 필요하지 않다.

색상 팔레트/설정/클릭 콜백/합성 renderer/PNG decoder/cache 경로 제거.
색상 mask 및 공유 color FTU는 IMG에서 제외. 원본 그림에는 재도색/blur 없음.
차량 그림 자체의 원본 해상도와 기존 고품질 JPEG 카드 전달 방식은 유지.

로깅/화면 끄기/조도 전환 수정판이 아니다. 실기 적용 확인은 별도다.

- UI-ID6-r26.img: 설치용. 자동 flash 하지 않는다.
- .sha256 / manifest.json / ubuntu-build.log: 최종 파일 검증 근거.
- ID6-r26-previews.zip: gallery.html 및 원본 차량/차종 선택 미리보기.
- ID6-r26-verified-tree.zip: PSdZData 없이 재패키징 가능한 검증 트리.

Linux mksquashfs → read-only kernel/full-tree diff → wrap → 전체 hash 검증.
검증 수치는 releases/id6-v5-r26/verification.json 및 manifest 확인.
소스: codex/id6-r26-release-20261009 / id6-v5-r26. main 변경 없음.
docs/HANDOFF.md와 docs/id6-r26-oem-only.md부터 읽는다.
