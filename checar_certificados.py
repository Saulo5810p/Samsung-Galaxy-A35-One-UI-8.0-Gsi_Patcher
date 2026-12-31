#!/usr/bin/env python3
"""Compara o certificado dos APKs da GSI com os mac_permissions. Nao altera a imagem.
Uso (dentro da pasta do repositorio): python checar_certificados.py /caminho/beta1_v4.img"""
import os, re, shutil, subprocess, sys, tempfile, zipfile

if len(sys.argv) != 2 or not os.path.isfile(sys.argv[1]):
    sys.exit(__doc__)
img = sys.argv[1]
sys.path.insert(0, os.path.abspath("tools"))
from common import dbg
from fix_btcert import signer_cert

out = os.path.abspath("certs")
os.makedirs(out, exist_ok=True)
xmls = {}
for part, path in (("plat", "/system/etc/selinux/plat_mac_permissions.xml"),
                   ("system_ext", "/system/system_ext/etc/selinux/system_ext_mac_permissions.xml"),
                   ("product", "/system/product/etc/selinux/product_mac_permissions.xml")):
    xmls[part] = dbg(img, "cat " + path)
r = subprocess.run(["su", "-c", "cat /vendor/etc/selinux/vendor_mac_permissions.xml"], capture_output=True) if shutil.which("su") else None
xmls["vendor"] = r.stdout if r and r.returncode == 0 else b""
if not xmls["vendor"] and os.path.isfile("mac.xml"):
    xmls["vendor"] = open("mac.xml", "rb").read()

signers = []
for part, data in xmls.items():
    print(f"{part}: {len(data)} bytes")
    if data:
        open(f"{out}/{part}_mac_permissions.xml", "wb").write(data)
    for s in re.findall(rb"<signer\b.*?</signer>", re.sub(rb"<!--.*?-->", b"", data, flags=re.S), re.S):
        sig = re.search(rb'signature="([^"]*)"', s)
        info = b",".join(re.findall(rb'seinfo value="([^"]*)"', s)).decode()
        pkgs = b",".join(re.findall(rb'<package name="([^"]*)"', s)).decode()
        signers.append((part, sig[1].lower() if sig else b"", info, pkgs))
        print(f"   seinfo={info} pacote={pkgs or '-'} cert=...{sig[1][-16:].decode() if sig else '?'}")

with tempfile.TemporaryDirectory() as tmp:
    apks = []
    for p in ("/system/framework/framework-res.apk",
              "/system/system_ext/priv-app/Settings/Settings.apk",
              "/system/system_ext/priv-app/SystemUI/SystemUI.apk"):
        f = os.path.join(tmp, os.path.basename(p))
        dbg(img, f"dump {p} {f}")
        if os.path.isfile(f) and os.path.getsize(f):
            apks.append(f)
    for f in apks:
        try:
            cert = signer_cert(open(f, "rb").read()).hex().encode()
        except BaseException as e:
            print(os.path.basename(f), "nao deu para ler o certificado:", e)
            continue
        hits = [f"{p}:seinfo={i}" + (f"(pacote {k})" if k else "") for p, c, i, k in signers if c == cert]
        print(f"APK {os.path.basename(f)} cert=...{cert[-16:].decode()} -> {', '.join(hits) or 'NENHUM signer'}")
