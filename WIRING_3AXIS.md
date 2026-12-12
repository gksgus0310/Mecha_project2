# Raspberry Pi 4B · Pico XYZ 배선

Pi의 GPIO 번호는 BCM이고 물리 핀은 40핀 헤더의 번호입니다. Pico 측 GPIO 번호는 GP로 표시합니다. Z축 신호 할당은 연습용이며 평가 펌웨어의 공식 할당을 확인하십시오.

| 축 | 신호 | Pi BCM | Pi 물리 핀 | Pico GPIO | Pico 물리 핀 | 방향 |
|---|---|---:|---:|---|---:|---|
| X | Encoder A | 17 | 11 | GP6 | 9 | Pico → Pi |
| X | Encoder B | 27 | 13 | GP7 | 10 | Pico → Pi |
| X | PWM + | 19 | 35 | GP10 | 14 | Pi → Pico |
| X | PWM − | 26 | 37 | GP11 | 15 | Pi → Pico |
| Y | Encoder A | 23 | 16 | GP27 | 32 | Pico → Pi |
| Y | Encoder B | 24 | 18 | GP26 | 31 | Pico → Pi |
| Y | PWM + | 20 | 38 | GP21 | 27 | Pi → Pico |
| Y | PWM − | 21 | 40 | GP20 | 26 | Pi → Pico |
| Z | Encoder A | 5 | 29 | GP2 | 4 | Pico → Pi |
| Z | Encoder B | 6 | 31 | GP3 | 5 | Pico → Pi |
| Z | PWM + | 12 | 32 | GP4 | 6 | Pi → Pico |
| Z | PWM − | 13 | 33 | GP5 | 7 | Pi → Pico |
| 공통 | Reset | 25 | 22 | 기존 입력 | 확인 필요 | Pi → Pico |

Pi와 Pico의 GND를 공통으로 연결합니다. Z의 엔코더 A/B는 기존 X/Y와 같은 외부 3.3 V 풀업을 사용합니다. 제어기는 엔코더 핀의 내부 풀업을 끕니다. 공급 전원 연결과 기존 Reset 배선은 실습 회로를 기준으로 합니다. Pi의 GPIO는 3.3 V 신호를 사용합니다. [Raspberry Pi GPIO 문서](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html) · [Pico 핀 배치](https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008309-DS-1-Pico-R3-A4-Pinout.pdf)

Pi 코드의 Reset은 GPIO25에 20 ms HIGH 펄스를 주고 LOW로 되돌립니다. Pico 측 Reset GPIO는 확인된 공식 배선을 사용하십시오. Pico 핀아웃의 온보드 LED GP25 표기는 Pi의 Reset용 BCM25와 별개입니다.

`xyz_pins.h`의 `Z_ENC_A`, `Z_ENC_B`, `Z_PWM_POS`, `Z_PWM_NEG`에 실제 Pi BCM을 기입한 뒤 관련 프로그램을 다시 빌드합니다. 위치 단위는 216카운트/회전과 1 mm/회전에서 환산하며 기존 4체배 엔코더 카운팅을 사용합니다.
