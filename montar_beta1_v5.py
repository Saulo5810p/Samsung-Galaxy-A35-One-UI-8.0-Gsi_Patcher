#!/usr/bin/env python3
"""Ajusta os certificados platform e media do plat_mac_permissions.xml aos dos APKs da GSI.
Uso (dentro da pasta do repositorio): python montar_beta1_v5.py /caminho/beta1_v4.img beta1_v5.img"""
import os, re, shutil, subprocess, sys, tempfile

if len(sys.argv) != 3:
    sys.exit(__doc__)
src, out = sys.argv[1:]
if not os.path.isfile("tools/common.py"):
    sys.exit("PAROU: rode dentro da pasta do repositorio")
if not os.path.isfile(src) or os.path.exists(out):
    sys.exit("PAROU: a entrada nao existe ou a saida ja existe")
sys.path.insert(0, os.path.abspath("tools"))
from common import PMP, VMP, dbg, die, rewrite
from fix_btcert import signer_cert

# seinfo -> APK da imagem que e assinado com essa chave
REF = {"platform": "/system/framework/framework-res.apk",
       "media": "/system/priv-app/DownloadProvider/DownloadProvider.apk"}
SIGNER = re.compile(rb'<signer signature="([0-9a-fA-F]+)">(.*?)</signer>', re.S)

def nocomment(x):
    return re.sub(rb"<!--.*?-->", b"", x, flags=re.S)

def cert_of(tmp, path):
    f = os.path.join(tmp, "x.apk")
    if os.path.exists(f):
        os.remove(f)
    dbg(src, f'dump "{path}" "{f}"')
    if not os.path.isfile(f) or not os.path.getsize(f):
        return None
    try:
        with open(f, "rb") as h:
            return signer_cert(h.read()).hex().encode()
    except (Exception, SystemExit):
        return None

def ls(d):
    for line in dbg(src, f'ls -p "{d}"').decode(errors="replace").splitlines():
        p = line.split("/")
        if len(p) > 5 and p[5] not in (".", "..", ""):
            yield p[5], p[2].startswith("04")

def all_apks():
    yield REF["platform"]
    for part in ("/system", "/system/system_ext", "/system/product"):
        for kind in ("app", "priv-app"):
            for name, isdir in ls(f"{part}/{kind}"):
                if isdir:
                    for f, sub in ls(f"{part}/{kind}/{name}"):
                        if not sub and f.endswith(".apk"):
                            yield f"{part}/{kind}/{name}/{f}"

old = dbg(src, "cat " + PMP)
if not old:
    die("nao li o plat_mac_permissions.xml")
r = subprocess.run(["su", "-c", "cat " + VMP], capture_output=True) if shutil.which("su") else None
vendor = r.stdout if r and r.returncode == 0 else b""
if not vendor and os.path.isfile("mac.xml"):
    vendor = open("mac.xml", "rb").read()
if not vendor:
    die("nao consegui ler o mac_permissions do vendor")
others = vendor
for n in ("system_ext", "product"):
    others += dbg(src, f"cat /system/{n}/etc/selinux/{n}_mac_permissions.xml")

new, swaps = nocomment(old), {}
with tempfile.TemporaryDirectory() as tmp:
    for info, apk in REF.items():
        found = [m for m in SIGNER.finditer(new) if f'seinfo value="{info}"'.encode() in m[2]]
        if len(found) != 1:
            die(f"esperava 1 signer {info}, achei {len(found)}")
        m, cert = found[0], cert_of(tmp, apk)
        if cert is None:
            die(f"nao li o certificado de {apk}; me envie esta saida")
        if m[1].lower() == cert:
            print(f"{info}: ja confere")
            continue
        rest = nocomment(others).lower() + new[:m.start()].lower() + new[m.end():].lower()
        if cert in rest:
            die(f"o certificado {info} ja esta em outro signer; me envie esta saida")
        swaps[m[1].lower()] = info
        new = new[:m.start(1)] + cert + new[m.end(1):]
        print(f"{info}: ...{m[1][-16:].decode()} -> ...{cert[-16:].decode()}")
    if not swaps:
        die("nada a corrigir")
    if len(new) > len(old):
        die("sem espaco no plat_mac_permissions.xml")
    new += b"\n" * (len(old) - len(new))

    signers = {m[1].lower() for x in (new, nocomment(others)) for m in SIGNER.finditer(x)}
    print("Conferindo os APKs (demora um pouco)...", flush=True)
    total, unmatched, lost = 0, {}, []
    for apk in all_apks():
        total += 1
        c = cert_of(tmp, apk)
        if c in swaps:
            lost.append(f"{apk} (usava o antigo {swaps[c]})")
        elif c not in signers:
            key = c[-16:].decode() if c else "ilegivel"
            unmatched.setdefault(key, []).append(os.path.basename(apk))
print(f"APKs lidos: {total}")
for c, names in unmatched.items():
    print(f"  sem signer ...{c}: {', '.join(names)}")
if lost:
    die("ha APKs assinados com a chave antiga:\n  " + "\n  ".join(lost))

print("Copiando a imagem...", flush=True)
try:
    shutil.copyfile(src, out)
    rewrite(out, PMP, old, new)
except BaseException:
    if os.path.exists(out):
        os.remove(out)
    raise
print("CONCLUIDO:", out)
