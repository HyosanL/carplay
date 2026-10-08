# BMW NBT EVO ID6 홈 원본 재검색 — 2026-10-08

## 결론

홈 그림 전체를 교체할 검증된 BMW ID6 원본 세트는 **확보하지 못했다**.
커뮤니티 그림으로 되돌린 r16은 사용자 요청과 어긋난 거절된 후보다.
`tools/prepare_id6_r16_candidate.py`는 복사/미리보기 생성 전에 중단한다.
기존 트리와 미리보기는 이력 보존용이며 승인된 결과나 설치 이미지가 아니다.
네이티브 로그/깨우기 수정 소스는 보존하지만 실차 해결 확인은 여전히 미완료다.

## 확인한 출처

1. BMW 덤프 분석: https://davidpetric.com/2025/06/23/bmw-nbt-evo-id6-system-dump-analysis/
   연결된 현재 저장소: https://git.davidpetric.com/thepetric/nbtevo-system-dump
   현재 README는 `Repository Moved - Access Restricted`다. ID6 18-03 등의
   자료는 요청에 따른 제한 접근이며 재배포/미러링도 금지한다. 파일을 받지 못했다.
   과거 URL/커밋/미러로 접근 제한을 우회하지 않는다. 저자에게 연락하지 않았다.
2. 공개 J29/Supra 추출: https://github.com/FarazzShaikh/j29-supra-id6-assets
   commit `155702ec4ef57aae78c6212602867cf0ee5b8310` 전체 재귀 트리
   3,052개 항목, PNG 1,137개를 조회했다. `assetDB/Domains/Main/Heroes/`는 없다.
   선택한 PNG 184개를 로컬 `build/id6-oem-original/`에 Git blob/SHA256 검증하여 보관.
   차량/온라인 서비스 hero PNG는 작은 평면 픽토그램이며 요청한 입체 홈 그림이 아니다.
   추가 확인한 `navi_startup*/bitmaps/navi_start_pad_end.png` 두 파일은 주황색
   지도 배경이다. `connected_drive_pad_mask`는 카드 마스크다. 빌딩/구형 입체 그림이 아니다.
   PBW/RSVI/SHD 포맷은 해독하지 않았으므로 그 안의 내용을 단정하지 않는다.
3. BMW 차량 홈 PNG를 직접 바꾸는 설명:
   https://davidpetric.com/2024/06/21/nbt-evo-id6-hacking-the-car-image/
   `/opt/hmi/ID5/data/ro/bmw/id6l/assetDB/Domains/Main/Heroes/hero_myvehicle_FXX`
   계열을 안내한다. 연결된 F32 커스텀 템플릿은 순정 홈 전체 세트나 F20 원본이 아니다.

## 이어서 할 일

사용자가 정당하게 접근 가능한 기존 BMW ID6 덤프/클론을 제공하거나 접근 권한을
확보하면 `bmw/id6l` 원본과 필요한 공통 리소스를 조사한다. 파일별 출처·해시·크기와
실제 화면 일치를 확인한 뒤 홈 모든 메뉴에 매핑한다. 권리/재배포 범위도 별도 확인한다.
원본이 없는 메뉴를 커뮤니티 그림이나 생성 이미지로 채우지 않는다.
단순 픽토그램 확보를 입체 홈 그림 확보나 홈 전체 교체 완료로 보고하지 않는다.

이번 재검색으로 새 UI 미리보기/설치 IMG는 만들지 않았다.

## 추가 GitHub 조사 및 PSdZData 경로

사용자가 PSdZData 추출 경로를 제안했다. 이것은 제한된 덤프 저장소에만
의존하지 않고 사용자가 보유한 펌웨어에서 원본을 확보할 수 있는 조사 경로다.
앞의 '원본 미확보'는 공개 덤프 조사 결과이며 추출 불가능이라는 의미가 아니다.

- https://github.com/speidy/BMW-SWE-extractor
  `extract.py` 소스를 읽었다. SWFL BIN/XML의 FLASH-SEGMENT 주소를 사용하며
  gzip/zlib 및 별도 unucl 실행 파일을 통한 NRV/UCL 압축 해제를 지원한다.
  NBT EVO HMI까지 정상 복원되는지는 실제 입력 파일로 아직 시험하지 않았다.
  압축 해제 실패 시 원래 압축 바이트를 저장하고 성공처럼 끝날 수 있어 그대로
  '추출 완료'로 믿으면 안 된다. 파일명 중복/범위/크기/내용 검증도 필요하다.
- https://github.com/CDFN/bmw-virtual-reader
  SWFL/BTLD와 XML/UCL을 이용하는 대안 도구. UI 원본 확보 검증은 아직 하지 않았다.
- https://github.com/Sq00ky/Supra-Headunit-RE
  그래픽 경로 목록과 파일 시스템 연구. 전체 PNG/홈 그림 세트가 아니라 경로 자료다.
- https://github.com/vandelayautollc/nbt-evo-reversing
  인증서 및 디버그 접근 연구이며 원본 그림 묶음이 아니다. 관련 플래시 도구 실행하지 않음.
- https://github.com/plujesz/bmw-f48-evo-lelv-linux-headunit-re
  중국산 애프터마켓 FlyThings 펌웨어 보관소. BMW 순정 ID6 덤프로 취급하지 않는다.
- https://github.com/MGD4096/iDriveLauncher-Android
  안드로이드 모방 런처. 아이콘 출처를 BMW 원본으로 검증하지 못했다. 적용하지 않음.
- https://github.com/SouheilHous/HMI_BMWX5
  Unity 차량 HMI 프로토타입. ID6 원본 덤프가 아니다.

GitHub exact 문자열 검색 `hero_myvehicle`, `id6_main_g30_hero`, `mesh.rsvi`는
결과가 없었다. 코드 검색은 전체 파일/바이너리 누락 가능성이 있으므로 GitHub에
원본이 절대 없다는 증명으로 사용하지 않는다. J29 및 Supra RE 릴리스 목록도 비어 있었다.

현재 D:/carplay 파일명, C:/D:/G: 최상위 폴더 및 사용자 Downloads 파일명을
제한적으로 확인했으나 PSdZData 입력은 발견하지 못했다. 전체 디스크 검색은 하지 않음.
다음 입력은 사용자가 보유한 PSdZData 폴더/압축파일 위치 또는 NBT EVO SWFL BIN/XML이다.
입력이 확보되면 오프라인으로 압축/파일 컨테이너를 풀고 `TargetPath=` 계열 파일 헤더와
Append 청크를 확인하여 BMW `bmw/id6l`, `bmwm`, `common`의 HMI 리소스를 복원·검증한다.
차량 플래시나 인증서 변경은 필요 작업으로 추정하지 않는다. 추출 후 실제 홈 원본 여부를
시각 확인하기 전에는 홈 전체 교체 가능/완료라고 보고하지 않는다.

## 개별 다운로드 검색 결과

2026-10-08 사용자 요청으로 Full 130GB 대신 필요한 파일의 공개 링크를 검색했다.
실기 파일 목록 작성자의 다음 자료에서 `SWFL_00002719`는 BMW HMI,
`SWFL_00002720`은 HMI Common으로 식별된다:
https://foorum.bmwclub.ee/viewtopic.php?t=312214
해당 작성자의 006_016_002 예시 파일 크기는 각각 395M/647M이다. 이것은
그 버전의 보고값이며 실제 다운로드 크기/모든 버전의 크기/전체 홈 리소스 확보를 보장하지 않는다.
과거 조사에서 예시로 보았던 2722/2723/2727은 음성 데이터다. UI 추출 우선 대상이 아니다.
BIN/XML의 버전이 일치하는 2719/2720을 우선 확보하고 실제 컨테이너 내용을 검사한다.

- https://www.bimmerscene.com/showthread.php?tid=2140
  게시자가 EVO 전용 18-03 패키지를 공유했지만 링크는 댓글로 해제하는 숨김 콘텐츠다.
  로그인/댓글 권한 없이 다운로드할 수 없었고 가입/댓글/연락하지 않았다.
- https://cartechnology.co.uk/showthread.php?page=4&tid=65818
  EVO 전용 약10GB/16GB 패키지 사용 보고와 개별 연락 공유 안내가 있다.
  실제 다운로드 링크는 확보하지 못했고 직접 페이지 열기는 403이다.
- https://drive.google.com/drive/folders/1uMVuDt3LQx2qX0GuCy1fcG4ww02qAgUT
  공개 폴더 HTML을 확인했다. 현재 `v4.61.20_PSdZData.7z.torrent`만 보인다.
  개별 SWFL이 아니므로 받지 않았다. 단일 압축 파일은 torrent 선택만으로
  내부 SWFL 두 파일만 받는다고 가정할 수 없다.
- https://www.car1337.com/threads/toyota-supra-s18t-psdzdata.1084/
  Supra S18T 자료이며 Full 링크는 등록 회원 전용. 공개된 구버전 MEGA 링크도
  웹 도구로 열리지 않았다. BMW 홈 리소스 포함 여부/크기 확인 전 내려받지 않았다.
- GitHub `MrKarpovich/PSDZData-Updater`는 이미 보유한 두 폴더에서 차분을 만드는
  도구일 뿐 다운로드 서버가 아니다. EXE를 실행하지 않았다.

결과: 검증된 BMW 2719/2720 개별 공개 다운로드 링크 미확보. 새 펌웨어 파일 다운로드 없음.
사용자가 위 EVO 전용 글에 정당하게 접근해 얻은 링크 또는 같은 버전의 BIN/XML을
제공하면 D:에서 크기 확인/제한 다운로드/해시 기록/오프라인 추출을 진행한다.
