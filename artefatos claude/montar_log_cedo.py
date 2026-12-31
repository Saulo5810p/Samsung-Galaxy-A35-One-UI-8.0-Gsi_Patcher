#!/usr/bin/env python3
"""Copia da GSI com captura de dmesg desde early-fs em /metadata e /cache.
Uso: python montar_log_cedo.py saida.img beta1_cedo.img PASTA_DO_REPOSITORIO"""
import os, shutil, subprocess, sys

if len(sys.argv) != 4:
    sys.exit(__doc__)
src, out, repo = sys.argv[1:]
tools = os.path.join(repo, "tools")
if not os.path.isfile(os.path.join(tools, "fix_su.py")):
    sys.exit("PAROU: nao achei " + tools + "/fix_su.py")
if not os.path.isfile(src) or os.path.exists(out):
    sys.exit("PAROU: a entrada nao existe ou a saida ja existe")
sys.path.insert(0, tools)
from common import RC, dbg, die, rewrite

LOOP = ("while true;do dmesg>/metadata/xlog.tmp&&mv /metadata/xlog.tmp /metadata/xlog_dmesg.txt;"
        "grep -q ' /cache ' /proc/mounts&&dmesg>/cache/xk.txt;sync;sleep 3;done")
NEW = ("on early-fs\n"
       f"    exec_background u:r:su:s0 root -- /system/bin/sh -c \"{LOOP}\"\n"
       "on post-fs-data\n"
       "    exec_background u:r:su:s0 root -- /system/bin/sh -c \"logcat -b all -f /cache/l.txt -r4096 -n2\"\n")

print("Copiando a imagem...", flush=True)
try:
    shutil.copyfile(src, out)
    if subprocess.run([sys.executable, os.path.join(tools, "fix_su.py"), out]).returncode:
        die("falhou em fix_su.py")
    old = dbg(out, "cat " + RC)
    if not old or b"u:r:su:s0" in old:
        die("init.rc ausente ou ja com patch; use a saida.img sem log")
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
    rewrite(out, RC, old, body + pad)
except BaseException:
    if os.path.exists(out):
        os.remove(out)
    raise
print("CONCLUIDO:", out)
