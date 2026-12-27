#!/bin/sh
# Somente leitura. Uso, na pasta do repositorio: sh tools/triagem.sh imagem.img
IMG=${1:?informe a imagem}
cat_img() { debugfs -R "cat $1" "$IMG" 2>/dev/null; }
echo "== magic ext4 (53 ef)"; dd if="$IMG" bs=1 skip=1080 count=2 2>/dev/null | od -An -tx1
echo "== su / permissive"; cat_img /system/etc/selinux/plat_sepolicy.cil | grep -E '^\((type su\)|typepermissive su\))'
echo "== mapping"; debugfs -R "ls -p /system/etc/selinux/mapping" "$IMG" 2>/dev/null | cut -d/ -f6
echo "== versao da politica do vendor"; su -c 'cat /vendor/etc/selinux/plat_sepolicy_vers.txt'
echo "== zygote"; getprop ro.zygote
echo "== genfscon (so lista)"
if [ -s vendor/vendor.cil ]; then python tools/fix_genfscon.py vendor/vendor.cil "$IMG"
else echo "falta vendor/vendor.cil (rode o patch.py uma vez)"; fi
