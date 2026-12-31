#!/usr/bin/env python3
"""Declara o A2DP no modulo "primary" do audio_policy_configuration.xml do vendor (montado no boot).
Uso (dentro da pasta do repositorio): python montar_beta1_v7.py beta1_v6.img beta1_v7.img"""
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
from fix_init import BTA   # mesma alteracao do --bt-audio do patch.py

XML = "/vendor/etc/audio_policy_configuration.xml"   # o que a AOSP le
NEW = ("on post-fs-data\n"
       f"    exec u:r:su:s0 root -- /system/bin/sh -c \"sed {BTA} {XML}|tr '~' \\'>/dev/apc.xml&&"
       "chmod 644 /dev/apc.xml&&chcon u:object_r:vendor_configs_file:s0 /dev/apc.xml&&"
       f"mount -o bind /dev/apc.xml {XML}&&echo btaudio ok>/dev/kmsg\"\n"
       "on boot\n"
       "    setprop persist.bluetooth.a2dp_offload.disabled true\n")

old = dbg(src, "cat " + RC)
if not old or b"/cache/a13.txt" not in old or b"apc.xml" in old:
    die("use a beta1_v6.img como entrada")
lines = old.rstrip(b"\n").split(b"\n")
while lines and (not lines[-1].strip() or lines[-1].startswith(b"#")):
    lines.pop()
keep, cont = [], False
for line in lines:
    s = line.strip()
    if not cont and (not s or s.startswith(b"#")):
        continue
    keep.append(line)
    cont = line.endswith(b"\\")
body = b"\n".join(keep) + b"\n" + NEW.encode()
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
