# ID7 방향 변경 — 2026-10-09

> **폐기된 방향:** 이후 사용자가 ID6로 돌아가며 홈 페이지당 3개 메뉴로 구성하도록
> 요청했고, ID7 중단을 확인했다. 이 문서의 ID7 계획을 현재 작업으로 실행하지 않는다.

사용자 최신 요청: PSdZData를 확보했으므로 ID6 대신 ID7풍으로 변경한다.
이 결정이 이전 ID6 시안 및 디자인 지침보다 우선한다.

## 현재 상태

- ID6 r17 검토 후보는 보존하되 새 디자인의 승인본이나 배포 기준으로 사용하지 않는다.
- 현재 추출·검사된 SWFL 2719/2720은 NBT 자료다. 이를 ID7 원본이라고 부르지 않는다.
- Full PSdZData 압축 파일은 존재하지만 ID7용 리소스의 위치·추출·해독은 미확인이다.
- 압축 목록에서 이름만으로 MGU/HMI 파일을 확정하지 못했다. 숫자 SWFL 식별과
  메타데이터 연결을 조사한 뒤 필요한 파일만 추출한다. 130GB 전체 해제는 하지 않는다.

## 다음 작업 순서

1. BMW Operating System 7의 실제 홈·앱 목록·설정·미디어 화면을 기준으로 삼는다.
   OS8/8.5 및 판매용 Android ID7 런처를 원본으로 혼동하지 않는다.
2. PSdZData의 ID7 대상 헤드유닛과 리소스 컨테이너를 식별한다.
3. 확보한 원본 그림을 먼저 사용자에게 보여준다. 확보 실패 시 이를 먼저 보고한다.
   OEM 원본 / 다른 세대 원본 / 새 제작을 구분하며 없는 그림만 스타일 맞춤 생성한다.
4. 10.25인치 기준 홈과 대표 하위 화면을 시안으로 제시한 뒤 전 화면에 확대 적용한다.
   기존 4열 ID6 카드를 그대로 두고 이름만 ID7으로 바꾸지 않는다.
5. 기존 앱 라우트·Bluetooth 기능·터치·iDrive·차량 데이터 연결을 보존한다.
   모션은 실제 앱에서 구현·검증 가능한 범위를 확인한다. 정적 PNG를 동작 검증으로
   취급하거나 BMW 실행 엔진 전체 포팅/동일 효과를 달성했다고 주장하지 않는다.

로그 폴더 미생성, screen-off 후 부팅 로고 재시작, 조도 연동은 여전히 미해결이다.
UI 세대 변경은 이 문제의 해결 근거가 아니다. 새 설치용 IMG는 아직 없다.

## 원본 디자인 참고

- BMW 공식 OS7 소개 (2018):
  https://www.press.bmwgroup.com/united-kingdom/article/detail/T0285445EN/new-bmw-cockpit-is-digital-intelligent-perfectly-tuned-to-the-driver-and-always-up-to-date?forceSitePreference=DESKTOP
- BMW 공식 2019 X5 소개 — 위젯과 페이지 전환:
  https://www.press.bmwgroup.com/usa/article/detail/T0281821EN_US/the-all-new-2019-bmw-x5-sports-activity-vehicle?language=en_US
