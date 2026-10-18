# PSdZData Full 로컬 선택 추출 — 2026-10-09

> **2026-10-12 사용자 요청으로 용량 정리 완료:**
> `D:/Downloads/v4.60.42_PSdZData.7z` Full 압축본 하나만 영구 삭제했다
> (137,707,046,576 bytes, 약128.25GiB). 다시 전체 PSdZData가 필요하면 재다운로드해야 한다.
> 아래 '원본은 변경/삭제하지 않는다'는 추출 당시 정책으로, 이번 직접 삭제 요청이 대체한다.
> 현재 ID6에 필요한 2719/2720 BIN/XML 네 파일과 `build/nbt-id6-original-inspection/`,
> UI 트리/미리보기/릴리스 IMG는 보존했다. 다른 Downloads 파일은 삭제하지 않았다.
> 삭제 전 두 BIN의 크기·SHA256을 inspection 보고서와 대조했고 관련193개 테스트를 통과했다.
> BIN2719 SHA256 `217c07bb156ed98f695c7b96d2011eafb4867f158dff6694f32a753965cf7704`.
> BIN2720 SHA256 `e71e5d1c7c9634fdf5d73a344e6e962f6980feb965eda446dd5352132f114501`.
> 일반 ID6 빌드는 보존된 추출 리소스를 사용한다. 아래7z 명령은 재다운로드 전 실행할 수 없다.

사용자가 제공한 입력: `D:/Downloads/v4.60.42_PSdZData.7z` (137,707,046,576 bytes).
원본은 변경/삭제하지 않는다. 전체를 풀지 않는다.
7-Zip 목록: LZMA2:32, Solid=+, Blocks=1. 따라서 선택 저장도 순차 압축 해제가 필요하며
다른 파일 처리명이 진행률에 나타나더라도 해당 파일을 디스크에 저장한다는 뜻은 아니다.

선택 버전 `007_051_002`, 두 BIN과 대응하는 두 XML:

| 입력 | 크기 | 7z 엔트리 CRC32 |
| --- | ---: | --- |
| swfl_00002719.bin.007_051_002 | 512,983,324 | 920882C2 |
| swfl_00002720.bin.007_051_002 | 758,420,888 | B305E1EA |
| 각 대응 XML | 3,601 | 목록으로 확인 후 내용 검사 |

선택 추출 위치: `build/psdzdata-id6-007-051-002-7zip/psdzdata/swe/swfl/`.
초기 Windows tar 추출은 순차 해제 진행 상태를 보기 위해 중단했다.
`build/psdzdata-id6-007-051-002/`의 0 byte 파일은 미완료 이력이며 입력으로 쓰지 않는다.

공식 7-Zip Extra 26.04를 GitHub 릴리스에서 받았으며 SHA256 확인:
`dc4b11d3399db18b063630137145f5585d8f7ac847bf3639bd1185d7d1f7cee0`.
캐시 `build/tools/7zip/`, 시스템 설치나 관리자 설정 변경 없음.

선택 추출 명령:

```powershell
& build/tools/7zip/x64/7za.exe x D:/Downloads/v4.60.42_PSdZData.7z -obuild/psdzdata-id6-007-051-002-7zip -y -bsp1 'psdzdata/swe/swfl/swfl_00002719.bin.007_051_002' 'psdzdata/swe/swfl/swfl_00002719.xml.007_051_002' 'psdzdata/swe/swfl/swfl_00002720.bin.007_051_002' 'psdzdata/swe/swfl/swfl_00002720.xml.007_051_002'
```

`tools/finish_nbt_inspection.ps1`는 해당 추출 프로세스의 PID/시작 시각을 확인해
종료를 기다린 뒤 두 입력을 검사한다. `tools/inspect_nbt_swe.py`는 크기·CRC·SHA256,
XML 구간 경계, UNCOMPRESSED 구간의 TargetPath 헤더와 CRC 검증된 PNG를 조사한다.
압축된 SWE 구간은 해독 완료로 가장하지 않고 skipped 상태를 보고한다.
결과 `build/nbt-id6-original-inspection/{2719,2720}/inspection.json`.
헤더와 그림은 가장 가까운 이전 헤더라는 관계만 기록하며 경로 소유권을 단정하지 않는다.
Append 컨테이너 및 scene 포맷 전체 복원 도구가 아니다. PNG 기본 검증 테스트 2개 통과.

현 단계: 선택 추출 진행 중. BMW 원본 홈 그림 확보/시각 승인/앱 교체/IMG 생성은 미완료.
모든 다운로드 펌웨어와 원본 리소스는 ignored build 및 사용자 Downloads에만 둔다.
