#!/usr/bin/env python3
"""Configuracoes: desliga a tela dividida (settings_support_large_screen), que reabre as telas no celular.
Uso (dentro da pasta do repositorio): python montar_beta1_v9.py beta1_v8.img beta1_v9.img"""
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

FLAG = "sys.fflag.override.settings_support_large_screen false\n"
NEW = "on boot\n    setprop " + FLAG + "    setprop persist." + FLAG

old = dbg(src, "cat " + RC)
if not old or b"apc.xml" not in old or b"large_screen" in old:
    die("use a beta1_v8.img como entrada")
lines = old.rstrip(b"\n").split(b"\n")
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
