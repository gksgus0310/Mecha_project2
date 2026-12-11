"""flash_pico.py : 버튼 없이 Pico에 uf2 올리기 (Pico가 PC USB에 정상 모드로 연결돼 있을 때)

  pip install pyserial
  python flash_pico.py --port COM5 --uf2 Project_2axis.uf2          (Windows)
  python3 flash_pico.py --port /dev/ttyACM0 --uf2 Project_2axis.uf2  (Linux)

원리: Pico SDK 펌웨어는 USB 시리얼을 1200 baud로 열었다 닫으면 BOOTSEL(RPI-RP2 드라이브)로 재부팅한다.
드라이브가 뜨면 uf2를 복사하고, Pico가 새 펌웨어로 재부팅한다. 드라이브를 못 찾으면 --drive로 지정.
"""
import argparse
import glob
import os
import shutil
import string
import sys
import time

import serial


def find_drive():
    cands = [f"{d}:\\" for d in string.ascii_uppercase] if os.name == "nt" else \
        glob.glob("/media/*/RPI-RP2") + glob.glob("/run/media/*/RPI-RP2") + glob.glob("/Volumes/RPI-RP2")
    for c in cands:
        if os.path.exists(os.path.join(c, "INFO_UF2.TXT")):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--uf2", required=True)
    ap.add_argument("--drive", default=None)
    o = ap.parse_args()
    drive = o.drive or find_drive()
    if not drive:
        try:
            serial.Serial(o.port, 1200).close()
        except serial.SerialException as e:
            print("port open failed (may already be rebooting):", e)
        for _ in range(30):
            time.sleep(0.5)
            drive = find_drive()
            if drive:
                break
    if not drive:
        sys.exit("RPI-RP2 drive not found: hold BOOTSEL while plugging in, then use --drive")
    shutil.copy(o.uf2, drive)
    print(f"copied {os.path.basename(o.uf2)} -> {drive}; Pico reboots into the new firmware")


if __name__ == "__main__":
    main()
