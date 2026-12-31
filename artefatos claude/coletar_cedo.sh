#!/system/bin/sh
# No TWRP: sh /external_sd/coletar_cedo.sh
OUT="$(dirname "$0")/log_cedo_$(date +%H%M%S)"
mkdir -p "$OUT" || exit 1
mount /metadata 2>/dev/null
mount /cache 2>/dev/null
cp /metadata/xlog* /cache/xk.txt /cache/l.txt* "$OUT/" 2> "$OUT/erros.txt"
ls -la /metadata /cache > "$OUT/lista.txt" 2>&1
cat /proc/last_kmsg > "$OUT/last_kmsg.txt" 2>> "$OUT/erros.txt"
sync
echo "Pasta: $OUT"
ls -la "$OUT"
