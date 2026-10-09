# ID6 r26 — 색상 합성 폐기 / 원본 차량 그림 복원

사용자가 색상 및 질감·선명도 문제로 색상 입히기 기능 제거를 요청했다.
r25 이후 모든 도장 review 시안은 승인되지 않았고 배포하지 않는다.

- 설정 → 차량 아이콘 선택과 28차종 선택·저장은 유지한다.
- 색상 팔레트 및 클릭 등록 제거. 중복 색상 설정 항목도 없다.
- native helper의 paint preference 읽기/쓰기, 합성/PNG decoder/cache 코드 제거.
- main[-resolution]-color.ftu, paint-MODEL.mask 및 팔레트 이미지를 생성하지 않는다.
- 기존 /data/id6-color.txt는 읽지 않으므로 과거 색상값과 무관하게 원본을 표시.
- 차량 선택 /data/id6-vehicle.txt와 15개 해상도별 getter 유지. 공장 초기화 불필요.
- PSdZData 원본 Hero를 고품질 카드 JPEG에 넣는 기존 원본 경로만 사용.
  재도색/roughness blur 없음. JPEG 품질94, chroma subsampling 0.
- 과거 배포본과 연구 원본은 보존. 역사적 color 관련 모듈은 r26에서 사용하지 않는다.
- 로깅 개발 중단 유지. 로그/화면 끄기/깨우기/조도 전환 수정판이 아니다.

검증: native 28차종 저장/재로딩, 예전 색상값 존재 시 원본 FTU 선택,
obsolete color action 거부, FTU 색상 컨트롤/마스크 제거 검사 및 회귀.
Linux mksquashfs xz/128KiB → kernel read-only/full-tree diff → wrap
→ 최종 IMG 재추출/전체 hash 검사. 제한 20,689,468 bytes. 자동 flash 금지.

최종 수치: releases/id6-v5-r26/verification.json 및 릴리즈 manifest.
다른 PC에서는 codex/id6-r26-release-20261009 또는 id6-v5-r26에서 재개.
main 변경 없음. 실기 적용 확인은 별도.
