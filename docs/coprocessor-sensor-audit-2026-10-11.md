# MCU / CAN의 GNSS·조도·기어 재조사

## 결론

보관 MCU/CAN을 실제 명령 실행과 정적 분석으로 다시 조사했다. **현재 앱에서 쓸 수 있는 GNSS fix/lost 또는 연속 조도(lux) 공급원은 확인하지 못했다.** 하드웨어에 그런 신호가 절대 없다는 결론은 아니다. 보관 버전과 설치된 MCU94/CAN44는 동일하다고 가정하지 않는다.

## 재현 가능한 범위

- 보관 ZIP: `references/old version 20241107BM113.zip`.
- CAN SHA256: `00b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e`.
- MCU SHA256: `00ce2ad38270d007a2d200a8d88f7671dbdf1eee2df8d2ec790702dba4b9f298`.
- 올바른 링크 기준: CAN `0x08002000`, MCU `0x08004000`. 과거 주소 표기는 재확인해야 한다.
- `py -3.12 -m tools.audit_coprocessor_sensors` 및 `tests/test_coprocessor_sensors.py`.
- CAN 표준 ID 2,048개를 원본 dispatcher에서 실행. 34개 ID가 비기본 handler로 분기한다. 모든 handler의 모든 입력/분기를 다 조사했다는 뜻은 아니다.

## 신호별 결과

| 항목 | 확인한 결과 | 적용 범위 |
|---|---|---|
| 전조등 | CAN `0x202` handler의 입력 byte가 FE/FF이면0, 나머지이면1. 송신 `8D`도 0/1 | 조도 원값이 아닌 Boolean 판단을 전달 |
| 조도 후보 `0x32E` | 보관 CAN의 dispatcher에서 기본 handler로 분기 | 이 버전에는 해당 ID 처리 경로 미확인; 설치 버전 부재 증명은 아님 |
| 기어 | 보관 `0x3F9`→`D0/4354`; 최신 실차 로그의34→32→33을 사용자가 P→R→D로 확인 | r37에 P/R/D만 사용.31=N 추정은 사용하지 않음 |
| 차량 속도 | 기존 앱의 `D0/4355` km/h 경로와 원본 변환 확인 | r37에서 CarPlay 송신 후보로 연결 |
| GNSS | GPS/GNSS/NMEA/GPGGA/GPRMC/satellite 문자열 미발견, fix/lost·좌표 공급원 미확인 | 문자열 부재만으로 수신기 자체가 없다고 단정하지 않음 |

MCU의 기존 GPS START/STOP 타입14는 원본 실행 경로상 내비/AUX 오디오 제어였다. 이름에 GPS가 있다고 GNSS 수신 상태로 해석하지 않는다. 정적 GPIO 조명 분기도 디지털 입력이며 연속 lux가 아니다. 미해석 `D0/11`, `4C/41` 등에 좌표·타각 의미를 임의로 붙이지 않는다.

## 터널/업데이트에 대한 영향

전조등이 최대300초 늦게 꺼질 수 있어 전조등+차량 속도만으로 터널 출구를 확정할 수 없다. 독립 GNSS 수신 상태가 없으므로 '전조등 ON+GNSS 단절 → GNSS 복귀 시 밝게' 자동 제어는 설치하지 않았다. 야간 터널 및 연속 터널에서도 오판 위험이 있다.

CAN 업데이트0%는 계속 미해결이다. r37은 MCU/CAN 펌웨어나 업데이트 명령을 바꾸지 않는다. 휴대폰 수신 확인 전 GNSS 대체 또는 배터리 절감도 주장하지 않는다.
