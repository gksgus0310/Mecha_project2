#!/bin/bash
# 피코가 파이 USB에 꽂혀 있을 때 펌웨어 올리기 (버튼 없이):  ./pi_flash.sh <파일.uf2>
# 1200 baud로 시리얼을 열었다 닫으면 피코가 BOOTSEL(RPI-RP2 드라이브)로 들어간다 → uf2 복사 → 자동 재부팅
UF2=${1:?uf2}
for d in /dev/ttyACM*; do
    [ -e "$d" ] && python3 -c "import serial,time; s=serial.Serial('$d',1200); time.sleep(0.3); s.close()" 2>/dev/null
done
dev=""
for i in $(seq 1 30); do
    dev=$(lsblk -o NAME,LABEL -rn | awk '$2=="RPI-RP2"{print $1}' | head -1)
    [ -n "$dev" ] && break; sleep 0.5
done
[ -z "$dev" ] && { echo "RPI-RP2 드라이브 없음 (피코 USB가 파이에 꽂혀 있나? BOOTSEL 누른 채 다시 꽂아도 됨)"; exit 1; }
mp=$(lsblk -o NAME,MOUNTPOINT -rn | awk -v d="$dev" '$1==d{print $2}')
if [ -z "$mp" ]; then sudo mkdir -p /mnt/rp2; sudo mount /dev/$dev /mnt/rp2; mp=/mnt/rp2; fi
sudo cp "$UF2" "$mp"/ && sync
echo "flashed $(basename "$UF2") via /dev/$dev ($mp)"
sleep 4
