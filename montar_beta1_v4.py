#!/usr/bin/env python3
"""Corrige ro.product.vndk.version e adiciona captura de log (dmesg + logcat).
Uso (dentro da pasta do repositorio): python montar_beta1_v4.py /caminho/saida.img beta1_v4.img"""
import os, re, shutil, subprocess, sys

if len(sys.argv) not in (3, 4):
    sys.exit(__doc__)
src, out = sys.argv[1:3]
repo = sys.argv[3] if len(sys.argv) == 4 else "."
tools = os.path.abspath(os.path.join(repo, "tools"))
if not os.path.isfile(os.path.join(tools, "common.py")):
    sys.exit("PAROU: rode dentro da pasta do repositorio (nao achei tools/common.py)")
if not os.path.isfile(src) or os.path.exists(out):
    sys.exit("PAROU: a entrada nao existe ou a saida ja existe")
sys.path.insert(0, tools)
from common import RC, dbg, die, rewrite

PROPS = ("/system/product/etc/build.prop", "/system/product/build.prop",
         "/system/system_ext/etc/build.prop", "/system/build.prop")
LINE = re.compile(rb"^ro\.product\.vndk\.version=Tiramisu$", re.M)
M = "/metadata/xlog"
LOOP = ("while true;do "
        f"dmesg>{M}.tmp&&mv {M}.tmp {M}_dmesg.txt;"
        f"logcat -b all -d>{M}.tmp2&&mv {M}.tmp2 {M}_logcat.txt;"
        f"getprop>{M}_prop.txt;cat /linkerconfig/ld.config.txt>{M}_ld.txt;"
        "sync;sleep 3;done")
NEW = ("on early-fs\n"
       f"    exec_background u:r:su:s0 root -- /system/bin/sh -c \"{LOOP}\"\n")

def pad_rc(old):
    keep, cont = [], False
    for line in old.split(b"\n"):
        s = line.strip()
        if not cont and (not s or s.startswith(b"#")):
            continue
        keep.append(line)
        cont = line.endswith(b"\\")
    body = b"\n".join(keep) + b"\n" + NEW.encode()
    free = len(old) - len(body)
    if free < 0:
        die("sem espaco no init.rc")
    pad = b""
    while free:
        k = min(free, 80)
        pad += b"#" * (k - 1) + b"\n"
        free -= k
    return body + pad

print("Copiando a imagem...", flush=True)
try:
    shutil.copyfile(src, out)
    found = 0
    for path in PROPS:
        old = dbg(out, "cat " + path)
        for line in old.split(b"\n"):
            if b"vndk" in line:
                print("  antes:", path, line.decode(errors="replace"))
        if not LINE.search(old):
            continue
        new = LINE.sub(lambda m: b"ro.product.vndk.version=33\n" + b"#" * (len(m[0]) - 27), old)
        rewrite(out, path, old, new)
        print("  corrigido:", path)
        found += 1
    if not found:
        die("nao achei ro.product.vndk.version=Tiramisu; me envie esta saida")
    if subprocess.run([sys.executable, os.path.join(tools, "fix_su.py"), out]).returncode:
        die("falhou em fix_su.py")
    old = dbg(out, "cat " + RC)
    if not old or b"u:r:su:s0" in old:
        die("init.rc ausente ou ja com patch; use a saida.img sem log")
    rewrite(out, RC, old, pad_rc(old))
except BaseException:
    if os.path.exists(out):
        os.remove(out)
    raise
print("CONCLUIDO:", out)
