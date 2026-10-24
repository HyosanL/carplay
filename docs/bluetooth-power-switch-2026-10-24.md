# BT 스위치 자체 OFF 고착 — r42와 구분

> 후속 r43 시험 설치판에서 부팅 계측·원본 worker 대기 연장·실패 확인 후 수동 재시도를 추가했다.
> [r43 문서](id6-r43-bt-power-trial.md) 참조. 아래 '새 IMG 없음'은 직접 전원 경로 조사 당시의 기록이다.
> r43도 실제 기기 고장 원인 일치와 복구는 아직 미확인이다.

사용자 재확인: 휴대폰 페어링/CarPlay 연결 실패 이전에 **헤드유닛 BT 전원 스위치 자체가 ON이 되지 않는다**.
r41에서 발생했고 r31 재설치 후 정상. 실패 당시 r41 ZIP은 없다. 기존 r36 ZIP의 정상 CarPlay 연결은
확인했지만, 이것이 r36의 OFF→ON 수동 조작까지 검증한 로그라는 뜻은 아니다.

## 원본 앱에서 확인한 경로

- `btsetting.ftu` 표시용 `SetBtSwitchRadioButton`은 ID22017이지만 실제 클릭 버튼은
  **ID20011 enableButton**이다. 클릭 테이블은 `0x1a3e24` → `0x19d1e4`로 연결된다.
- `0x1387a0 bt::is_on()`이 OFF면 `0x13a000 bt::power_on()` 호출.
- `bt_power_key=true`를 저장한 후 `0x139a24`에서 **`AT#P1\r\n`**을 만든다.
  끄기는 `AT#P0\r\n`. `0x1399dc bt::send_data`가 열린 serial FD로 실제 write를 시도한다.
- serial FD가 음수면 write 자체를 하지 않고 실패 반환. 부분 write/오류도 실패.
  현재 전원 함수/클릭 콜백은 이 실패를 사용자에게 별도 표시하지 않는다.
- 켜기 명령만으로 `is_on` 상태를 참으로 바꾸지 않는다. 수신 파서의 `IS` 처리
  `0x13e3a0` 경로가 ON 상태를 설정하고, `ST` 처리 `0x13dc28`은 OFF 및 정보를 초기화한다.
- 초기화 worker `0x13b724`는 라이선스 파일 확인 후 `/bin/bt.sh`를 준비하고,
  `SystemProperties::setString("ctl.start", "bt")`로 서비스를 요청한다.
  `/dev/BT_serial` 존재 대기는 5ms 간격 약2.5초이며, 없는 경우 worker가 오류로 종료된다.
  이때 스위치를 다시 눌러도 이 worker를 새로 시작하는 경로는 확인되지 않았다.
  **타임아웃이 이번 기기에서 실제 발생했다는 증거는 아니다.**
- `bin/blink`는 별도 실행파일이고 직접 DT_NEEDED는 libc/asound/log/gcc뿐이다.
  `libiap.so`는 `bin/lylinkapp`의 직접 의존성이다. iAP 결함만으로 BT 데몬 기동 실패를
  단정할 수 없으며, 서비스 간 간접 상호작용 유무까지 배제한 것은 아니다.

## 비교·오프라인 실행

`tools/audit_bluetooth_power.py`, `tests/test_bluetooth_power.py`를 추가했다.

```powershell
python -m tools.audit_bluetooth_power
python -m pytest tests/test_bluetooth_power.py -q
```

보관 r36/r41의 실제 ARM onClick → 전원 함수 → 명령 생성 → send_data/write 분기를 실행한다.
정상 FD, FD 없음, write 실패/부분 전송, 기존 ON/OFF를 비교한 **12개 시험 통과**.
양쪽 모두 동일 명령을 생성하며, 응답을 넣지 않으면 ON 상태를 가짜로 만들지 않는다.
BT FTU 26개도 r36/r41 바이트 동일. 전원 함수 자체도 동일하며, 초기화/송신 경로의
진단용 호출 분기 주소는 추가 코드 배치에 따라 달라진다. 전체 GUI가 같다는 뜻은 아니다.

외부 UI/storage/libc는 stub, 진단 helper 호출은 우회, listener tree/일부 loader 초기 상태는 fixture다.
**물리 터치 수신, 실제 BT worker/데몬 실행, 라이선스/드라이버, 무선 전원 및 복구 시험이 아니다.**

## 현재 결론과 남은 증거

직접 전원 제어 코드에서 r36→r41 회귀는 아직 입증하지 못했다. OFF 고착은 최소 다음을 구분해야 한다.

1. 터치/조그 입력이 ID20011 콜백에 도달하지 않음.
2. 콜백은 도달하지만 BT 서비스/serial 준비 실패로 명령을 보낼 수 없음.
3. 명령 write는 완료됐지만 응답이 없거나 곧바로 OFF 응답이 옴.

이 중 어느 것이 실기 원인인지 정할 실패 당시 기록이 없다. 이미 정상 r31로 복구했으므로
기존 정상 ZIP이나 합성 실패 시험을 실패 당시 증거로 바꾸지 않는다.

**r42는 별도 iAP 교착 수정 후보이지, BT 전원 스위치 복구가 입증된 수정판이 아니다.**
그것만으로 이번 증상이 해결됐다고 설명하거나 재설치를 요구하지 않는다.
이번 전원 경로 조사에서는 앱 바이너리·IMG·MCU/CAN·페어링·실기 설정을 변경하지 않았으며
새 릴리스도 만들지 않았다. 후속은 실패 당시 콜백/서비스 시작·serial FD/write/IS·ST 수신을
함께 확보하는 계측 또는 부팅 환경에서의 해당 경로 재현이 필요하다.
