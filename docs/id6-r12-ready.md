# ID6 r12 — Ubuntu 빌드 준비

Windows 로컬 검증: 회귀 558 passed / 10 skipped / 10 deselected,
추가 패키지 검증 2 passed. 1,570개 공유 트리 파일 SHA256 일치.
Ubuntu 전용 셸 테스트 4개는 빌드 시작 시 실행된다. 실차 성공을 뜻하지 않는다.

- 후보 트리: `build/id6-v5-r12-ready-tree`
- 미리보기/해시: `build/id6-v5-r12-ready`
- 공유 폴더: `C:/Shared/id6-v5-r12-ready`

Ubuntu에서:

```bash
bash /home/user/Shared/id6-v5-r12-ready/build_id6_v5_user.sh
```

`python3`, `squashfs-tools`, sudo 권한이 필요하다. Python 패키지 설치는 불필요하다.
실제 Linux mksquashfs(xz/128KiB), 읽기 전용 커널 마운트/전체 파일 비교,
zkfw wrap, 최종 IMG 재추출/전체 SHA256 비교까지 한 번에 수행한다.
기존 출력은 덮어쓰지 않으며 차량에는 자동 설치하지 않는다.

성공 출력: `UI-ID6-v5-r12.img`, `ID6_V5_UBUNTU_BUILD_OK`.
최종 크기·상한 대비 여유·SHA256은 함께 생성되는 빌드 로그에서 확인한다.
상한 **20,689,468 bytes**는 알려진 OTA 크기를 이용한 보수적 제한이며 실제 파티션
용량 측정값은 아니다. 초과 시 중단한다. 성공 문구 없이 이미지를 설치하지 않는다.

## 반영 사항

- 게이지 눈금/바늘만 논리 28px 아래로 이동. 중앙 숫자/단위 위치 고정.
- 속도 0–260 km/h, RPM 0–6 ×1000. 하단 부가 정보와 설명 문구 제거.
- 하위 화면 회색 장식 패널 제거, 기존 홈 유지.
- 화면 끄기: 홈 좌상단 영역 700ms 길게 누른 뒤 손을 떼면 SDK screenOff.
  다음 새 터치로 복귀하며 해당 터치는 앱에 전달하지 않음. 15초 자동 복귀 없음.
- 최저 밝기: 물리 호출값 40→38, 41→40만 조정. 저장 설정 변경 없음.
- 2580: logcat과 독립된 native RX 수집 시작, USB에 즉시 상태 내보내기.
- 2582: 현재 로그와 상태 내보내기. usb1/2/3 및 공백 경로 지원.
  USB의 `ID6-DIAG-*` 폴더 및 `EXPORT-COMPLETE.txt` 확인.
  RX 파일은 4MiB 제한. USB 스크립트를 실행하지 않는다.

코드/ARM 에뮬레이션 테스트와 실차 동작은 별개다. 실차 화면 끄기, USB 기록,
Bluetooth, 밝기, 속도/RPM 갱신은 확인이 필요하다. CAN 업데이트 0% 및 조도 기반
즉시 주야간 전환은 미해결이며 버전/ACK 검사를 무조건 우회하지 않는다.
