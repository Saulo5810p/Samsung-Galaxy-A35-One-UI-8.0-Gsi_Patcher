#!/system/bin/sh
# Coleta o log do boot que falhou. Rodar no terminal do TWRP:
#   sh /external_sd/coletar2.sh
# So le do aparelho; grava apenas na pasta onde este script esta.

BASE=$(dirname "$0")
OUT="$BASE/log_gsi_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT" || { echo "Nao consegui criar a pasta em $BASE"; exit 1; }

# 1) Kernel do boot ANTERIOR (o mais importante)
cat /proc/last_kmsg > "$OUT/last_kmsg.txt" 2> "$OUT/erros.txt"

# 2) pstore, se existir
mkdir -p "$OUT/pstore"
cp /sys/fs/pstore/* "$OUT/pstore/" 2>> "$OUT/erros.txt"

# 3) Contexto: motivo do reinicio, estado do DSU e boot atual (TWRP)
cat /proc/reset_reason > "$OUT/reset_reason.txt" 2>> "$OUT/erros.txt"
cat /proc/cmdline > "$OUT/cmdline_twrp.txt" 2>> "$OUT/erros.txt"
dmesg > "$OUT/dmesg_twrp.txt" 2>> "$OUT/erros.txt"
ls -lR /metadata/gsi > "$OUT/dsu_arquivos.txt" 2>> "$OUT/erros.txt"
for f in /metadata/gsi/dsu/install_status /metadata/gsi/dsu/boot_indicator; do
    [ -f "$f" ] && { echo "== $f"; cat "$f"; echo; } >> "$OUT/dsu_estado.txt"
done

# 4) logcat gravado pela GSI em /cache (opcao --log do patch.py)
mount /cache 2>/dev/null
cp /cache/l.txt* /cache/k.txt "$OUT/" 2>> "$OUT/erros.txt"
{ grep ' /cache ' /proc/mounts; ls -la /cache; } > "$OUT/cache.txt" 2>&1

sync

echo "----- RESULTADO -----"
echo "Pasta: $OUT"
echo "last_kmsg: $(wc -c < "$OUT/last_kmsg.txt") bytes"
echo "Linhas com 'init:': $(grep -c 'init:' "$OUT/last_kmsg.txt")"
echo "Arquivos de logcat:"
ls "$OUT"/l.txt* "$OUT"/k.txt 2>/dev/null || echo "  NENHUM"
