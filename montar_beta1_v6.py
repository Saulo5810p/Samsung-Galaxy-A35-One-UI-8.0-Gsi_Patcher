#!/usr/bin/env python3
"""Desliga o perfil LE Audio do Bluetooth e troca a gravacao de log (vai para /cache/a13.txt).
Uso (dentro da pasta do repositorio): python montar_beta1_v6.py beta1_v5.img beta1_v6.img"""
import os, shutil, sys

if len(sys.argv) != 3:
    sys.exit(__doc__)
src, out = sys.argv[1:]
if not os.path.isfile("tools/common.py"):
    sys.exit("PAROU: rode dentro da pasta do repositorio")
if not os.path.isfile(src) or os.path.exists(out):
    sys.exit("PAROU: a entrada nao existe ou a saida ja existe")
sys.path.insert(0, os.path.abspath("tools"))
from common import RC, dbg, die, rewrite

SH = '    exec_background u:r:su:s0 root -- /system/bin/sh -c "'
NEW = ("on post-fs-data\n"
       + SH + 'logcat -b all -f /cache/a13.txt -r8192 -n4"\n'
       "on property:sys.boot_completed=1\n"
       # 4194304 = bit 22 = BluetoothProfile.LE_AUDIO
       + SH + "settings put global bluetooth_disabled_profiles 4194304;"
       'settings get global bluetooth_disabled_profiles>/cache/a13_bt.txt"\n')

old = dbg(src, "cat " + RC)
lines = old.split(b"\n")
# tira o laco de log da v4 (a linha do exec e o "on early-fs" logo acima)
hit = [i for i, l in enumerate(lines) if b"/metadata/xlog" in l]
if len(hit) != 1 or lines[hit[0] - 1].strip() != b"on early-fs":
    die("nao achei o bloco de log da v4/v5 no init.rc")
del lines[hit[0] - 1:hit[0] + 1]
while lines and (not lines[-1].strip() or lines[-1].startswith(b"#")):
    lines.pop()
body = b"\n".join(lines) + b"\n" + NEW.encode()
free = len(old) - len(body)
if free < 0:
    die("sem espaco no init.rc")
while free:
    k = min(free, 80)
    body += b"#" * (k - 1) + b"\n"
    free -= k

print("Copiando a imagem...", flush=True)
try:
    shutil.copyfile(src, out)
    rewrite(out, RC, old, body)
except BaseException:
    if os.path.exists(out):
        os.remove(out)
    raise
print("CONCLUIDO:", out)
