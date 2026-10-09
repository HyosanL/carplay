# ID6 r21 — 카드 크기 / 차량 이동 / 설정 통합

사용자 r20 실기 피드백: 홈 넘김 중 차량 그림만 고정되어 잠깐 떠 있다 사라짐,
차량 선택 버튼이 보이지 않음. r20의 picture overlay 방식은 폐기했다.

- r19 축소 전 550×600 기준 가로 90%, 세로 95% → 495×570. 카드 간격 60px 유지.
- 상하 여백 75px. 좌우 화살표 중심은 카드 외곽과 화면 외곽 사이 여백의 중간(반올림 1px 이내).
- 차량을 별도 고정 picture가 아닌 slide item의 전체 그림에 합성한다.
  SDK가 카드와 차량을 함께 이동하므로 200ms picture 교체 타이머에 의존하지 않는다.
- 원본 설정/화면비 파일 선택기를 먼저 실행한 뒤, 저장된 차종에 맞는 main FTU를 사용한다.
  기존 항목 ID와 콜백/경로는 유지. 모델별 16개 화면비/설정 변형을 모두 제공한다.
- 차량 선택은 저장되고 **다음 앱 시작 시 적용**한다. 선택 후 강제 재부팅하지 않는다.
- 설정 → 시스템 정보(OTA/공장 초기화가 있는 페이지)에 같은 버튼 스타일로
  차량 아이콘 선택 / 진단 로그 시작 / 로그 종료·내보내기를 세 번째 행에 배치한다.
  상단 독립 버튼은 제거. 기존 8개 시스템 버튼과 버전 표시는 모두 유지한다.
- OEM F바디 25종 + G바디 3종(총 28종). 추출되지 않은 차종을 다른 모델로 가장하지 않는다.
- 실제 ID6 배경 텍스처 유지. 차량 원본 PNG는 audit cache에 보존한다.
  배포용 차량 전체 카드와 선택용 썸네일은 JPEG quality 94, chroma subsampling 0.
  전체 카드는 restart rows 1로 인코딩한다.
  정상/선택 그림을 인접 fragment에 압축해 128KiB xz 및 파티션 제한을 유지한다.
  배포 그림은 원본 PNG 무손실 파일과 동일하다고 주장하지 않는다.

Ubuntu 빌드: `tools/build_id6_r19_vm.py`(이름은 호환용, 출력은 r21).
실제 Linux mksquashfs → 읽기 전용 kernel mount/full-tree diff → max-bytes wrap →
최종 재추출 전체 SHA256 비교를 모두 통과한 IMG만 배포한다.
정적 미리보기/ARM 에뮬레이션/native harness는 실기 동작 증거와 구분한다.
화면 끄기/깨우기/USB 로그는 r19 구현 유지, 실제 장치 성공은 아직 미확인.
조도 기반 즉시 전환은 해결되지 않았다.

이전 r20 릴리즈는 유지하며 main은 변경하지 않는다.
다른 PC에서는 r21 릴리즈의 verified-tree ZIP으로 PSdZData 없이 재패키징할 수 있다.
새 차량 그림/원본 UI 재생성은 PSdZData 검사 cache가 필요하다.

검증 완료: IMG 20,533,820 bytes (한도 20,689,468; 여유 155,648).
Linux 읽기 전용 kernel mount/full-tree diff, IMG 재추출 2,145개 전체 hash 일치.
관련 pytest 167 passed, Ubuntu native C harness 및 ARM helper 빌드 성공.

SDK 참고: [앱 열기/닫기 — 시작 Activity는 closeActivity로 닫을 수 없음](https://developer.flythings.cn/zh-hans/open_close_app.html).
