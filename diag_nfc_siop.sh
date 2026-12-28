#!/bin/sh
# So LE a imagem. Uso: sh diag_nfc_siop.sh original.img
IMG="$1"
[ -f "$IMG" ] || { echo "Uso: sh diag_nfc_siop.sh original.img"; exit 1; }
ls_img() { echo "== $1"; debugfs -R "ls -p $1" "$IMG" 2>/dev/null | awk -F/ '$6!="" && $6!="." && $6!=".." {print $6, $7}'; }

ls_img /system/priv-app/NfcNci
ls_img /system/priv-app/NfcNci/lib/arm64
echo "== libs com 'nfc' no nome em /system/lib64 e system_ext/lib64"
for d in /system/lib64 /system/system_ext/lib64; do
    debugfs -R "ls -p $d" "$IMG" 2>/dev/null | awk -F/ -v d="$d" 'tolower($6) ~ /nfc/ {print d "/" $6, $7}'
done

echo "== arquivos que contem a politica termica (GPUFreqMax)"
BS=$(debugfs -R stats "$IMG" 2>/dev/null | awk '/^Block size:/ {print $3}')
grep -abo GPUFreqMax "$IMG" | cut -d: -f1 | while read -r off; do
    echo $((off / BS))
done | sort -un | while read -r blk; do
    ino=$(debugfs -R "icheck $blk" "$IMG" 2>/dev/null | awk 'NR==2 {print $2}')
    case "$ino" in ''|*[!0-9]*) continue ;; esac
    debugfs -R "ncheck $ino" "$IMG" 2>/dev/null | awk 'NR==2 {print $2}'
done | sort | uniq -c
echo FIM
