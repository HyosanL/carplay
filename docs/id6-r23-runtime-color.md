# ID6 r23 — 앱 내부 차량 색상 합성 시험판

## 범위와 실기 상태

2026-10-09 사용자가 r22 설치 후 차량 변경이 정상 적용된다고 확인했다.
그 수정은 유지한다. r23은 요청한 **색상 합성 실험판**이며 색상 기능의 기기 검증은 별도다.
현재 차체 마스크를 만든 모델은 F20 하나다. 나머지 27종은 선택 기능과 원본 색상을 유지하며
색상 버튼을 숨기고 지원 범위를 표시한다. 모든 F바디에 합성된다고 주장하지 않는다.

설정 → 차량 아이콘 선택 → F20 선택 → 색상 선택 탭에서 원본 또는 9종을 선택한다.
선택값을 `/data/id6-color.txt`에 한 자리 ASCII로 저장한다. 파일 fsync → rename →
디렉터리 fsync 후 완료 표시. **다음 앱 시작 또는 재부팅 때 적용**되며 즉시 미리보기는 아니다.
원본을 선택하면 원래 회색 그림과 FTU로 복귀한다.

## 팔레트와 합성 방법

BMW F20/F21 공식 브로슈어의 색상명/코드를 사용했다.
[BMW 공식 자료](https://www.bmw.cz/content/dam/bmw/marketCZ/bmw_cz/topics/pricelists-brochures/brochures/F20F21_PSL44_EAL_web.pdf.asset.1542775245600.pdf)

알파인 화이트 300, 미네랄 화이트 A96, 블랙 사파이어 475, 제트 블랙 668,
글레이셔 실버 A83, 미네랄 그레이 B39, 에스토릴 블루 B45, 멜버른 레드 A75,
메디터레이니언 블루 C10. RGB는 측색 데이터가 아닌 화면용 근사값이다.
이는 BMW의 원본 색상별 Hero나 원본 도장 렌더러가 아니다.

`mods/native_color.h`는 기존 F20 정상/선택 JPEG를 읽어 명시적인 차체 영역만 합성한다.
창문/타이어/램프/그릴/로고와 카드 배경을 마스크에서 제외한다. 원본 명암을 사용하며
광택/금속성/진주펄을 실제 재현하지 못한다. 다른 차종에는 별도 마스크 검증이 필요하다.

앱 ARM helper가 수행하는 동일한 C 코드를 Ubuntu에서 실행해 미리보기를 만들었다.
Python은 결과 합성판 배치와 검증에만 사용하며 차량 재색상 처리는 수행하지 않는다.
NanoJPEG 1.3.5 MIT decoder를 원문/라이선스 그대로 `mods/vendor/nanojpeg.c`에 포함했다.
[저자](https://keyj.emphy.de/nanojpeg/), [원본 소스](https://svn.emphy.de/nanojpeg/trunk/nanojpeg/nanojpeg.c).
자체 PNG encoder는 stored DEFLATE를 사용하므로 외부 libpng/zlib 의존성이 없다.

## 저장과 용량

색상별 차량 파일 20개를 IMG에 넣지 않는다. 기존 두 JPEG와 작은 팔레트 버튼만 사용한다.
앱 시작 시 `/tmp/id6-color-n.png`, `/tmp/id6-color-s.png` 두 고정 경로에 합성한다.
각 파일 약 847KB, 두 staging 파일까지 최대로 약 3.4MB이며 색상별 파일은 누적되지 않는다.
이미지 생성 실패 시 원본 FTU를 선택한다. libid6native.so 위치에서 기존 UI 경로를 찾는다.
컬러 FTU도 전체 slide item 그림으로 구성하여 페이지 이동시 고정 overlay를 사용하지 않는다.
SDK의 absolute PNG 경로를 사용하나 실제 기기에서 slide item 표시 여부는 아직 확인되지 않았다.

## 유지 / 검증 / 다른 PC

홈 크기, OEM 배경/화살표, 기존 앱 기능, 차량 선택 저장 수정 유지.
화면 끄기 코드는 변경하지 않았다. 로깅 개발은 사용자 요청으로 중단하고 기존 구현만 유지한다.
이 릴리즈로 로깅/화면 깨우기/조도 전환이 해결되었다고 주장하지 않는다.

Ubuntu native C persistence harness, 실제 ARM callback emulation, 팔레트/FTU 배치 검사,
정상/선택 20개 합성 그림의 마스크 밖 픽셀 일치 검사와 보호 지점 검사를 수행한다.
최종 수치/해시는 `releases/id6-v5-r23/verification.json`과 릴리즈 manifest를 따른다.
Linux mksquashfs xz/128KiB → read-only kernel mount/full-tree diff →
max 20,689,468-byte zkfw wrap → 최종 재추출 전체 SHA256 일치 검증은 필수다.

`codex/id6-r23-release-20261009` 또는 `id6-v5-r23` 태그에서 이어간다. main 변경 없음.
PSdZData cache 없는 PC는 verified-tree ZIP으로 동일 트리를 재패키징할 수 있다.
원본 UI를 다시 생성하려면 로컬 PSdZData 검사 cache가 필요하다.
VM 비밀번호/디스크/PSdZData 원본/개인 로그를 저장소에 넣지 않는다. 자동 flash 금지.

