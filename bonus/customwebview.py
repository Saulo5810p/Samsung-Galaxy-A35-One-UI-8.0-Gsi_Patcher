#!/usr/bin/env python3
"""Adiciona o Ungoogled WebView como provedor de WebView, por um overlay estatico (RRO).
Altera a propria imagem. Nao mexe no framework-res.apk.
Uso: python bonus/customwebview.py saida.img [--framework=framework-res.apk]
Rode depois do adicionar_system_apps.py e ANTES do debloat.py.
Termux: pkg install -y aapt2 apksigner openjdk-21
"""
import os, re, shutil, subprocess, sys, tempfile
from adicionar_system_apps import ROOT, check, dbg, die, exists, make_room, put, read_list, script

PKG = "org.ungoogled.chromium.webview"
OVERLAY = "xaulinxs.overlay.webview"
NAME = "XaulinXsWebViewOverlay"
XML = """<?xml version="1.0" encoding="utf-8"?>
<webviewproviders>
    <webviewprovider description="Ungoogled WebView" packageName="%s" availableByDefault="true" />
    <webviewprovider description="Android System WebView" packageName="com.google.android.webview" availableByDefault="true" />
</webviewproviders>
""" % PKG
MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="%s">
    <overlay android:targetPackage="android" android:isStatic="true" android:priority="999" />
    <application android:hasCode="false" />
</manifest>
""" % OVERLAY

def out(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode:
        die(" ".join(cmd[:2]) + " falhou:\n" + r.stderr[-800:])
    return r.stdout

def check_apk(img):
    items = [(s, d) for s, d in read_list(os.path.join(ROOT, "bonus", "apps_sistema.txt"))
             if out("aapt2", "dump", "packagename", s).strip() == PKG]
    if not items:
        die("nenhum APK de apps_sistema.txt tem o pacote " + PKG)
    src, dest = items[0]
    with open(src, "rb") as f:
        if dbg(img, "cat " + dest) != f.read():
            die("o WebView ainda nao esta na imagem. Rode antes o adicionar_system_apps.py")
    tree = out("aapt2", "dump", "xmltree", "--file", "AndroidManifest.xml", src)
    if "com.android.webview.WebViewLibrary" not in tree:
        die("o APK nao declara com.android.webview.WebViewLibrary: nao serve como WebView")
    if "uses-static-library" in tree:
        die("o APK depende de uma biblioteca estatica (tipo Trichrome)")
    sdk = re.search(r"targetSdkVersion\([^)]*\)=(?:\(type 0x10\))?(0x[0-9a-f]+|\d+)", tree)
    if sdk:
        print("targetSdk do WebView:", int(sdk[1], 0))
        if int(sdk[1], 0) < 33:
            print("  AVISO: targetSdk antigo; o sistema pode recusar este WebView.")

def listdir(img, path):
    rows = (l.split("/") for l in dbg(img, "ls -p " + path).decode(errors="replace").splitlines())
    return [(r[5], int(r[2], 8)) for r in rows if len(r) > 6 and r[5] not in (".", "..") and r[1] != "0"]

def overlays(img, folder):
    for name, mode in listdir(img, folder):
        if name.endswith(".apk"):
            yield f"{folder}/{name}"
        elif mode & 0o170000 == 0o040000 and name != "config":
            for sub, _ in listdir(img, f"{folder}/{name}"):
                if sub.endswith(".apk"):
                    yield f"{folder}/{name}/{sub}"

def defines_webview(img, path, tmp):
    f = os.path.join(tmp, "o.apk")
    with open(f, "wb") as h:
        h.write(dbg(img, "cat " + path))
    r = subprocess.run(["aapt2", "dump", "resources", f], capture_output=True, text=True, errors="replace")
    return "xml/config_webview_packages" in r.stdout

def build(framework, tmp):
    res = os.path.join(tmp, "res", "xml")
    os.makedirs(res)
    with open(os.path.join(res, "config_webview_packages.xml"), "w") as f:
        f.write(XML)
    man = os.path.join(tmp, "AndroidManifest.xml")
    with open(man, "w") as f:
        f.write(MANIFEST)
    flat, apk = os.path.join(tmp, "res.zip"), os.path.join(tmp, NAME + ".apk")
    out("aapt2", "compile", "--dir", os.path.join(tmp, "res"), "-o", flat)
    out("aapt2", "link", "-I", framework, "--manifest", man, "--min-sdk-version", "31",
        "--target-sdk-version", "36", "-o", apk, flat)
    key = os.path.join(ROOT, "bonus", "overlay.keystore")
    if not os.path.exists(key):
        out("keytool", "-genkeypair", "-keystore", key, "-storepass", "android", "-keypass",
            "android", "-alias", "o", "-keyalg", "RSA", "-keysize", "2048",
            "-validity", "10000", "-dname", "CN=XaulinXs")
    out("apksigner", "sign", "--ks", key, "--ks-pass", "pass:android", apk)
    with open(apk, "rb") as f:
        return f.read()

def enable_in_config(img, partition):
    """Se a particao tem overlay/config/config.xml, o overlay precisa estar listado nele."""
    cfg = partition + "/overlay/config/config.xml"
    if not exists(img, cfg):
        return
    old = dbg(img, "cat " + cfg)
    if OVERLAY.encode() in old:
        return
    line = f'    <overlay package="{OVERLAY}" mutable="false" enabled="true" />\n</config>'.encode()
    if old.count(b"</config>") != 1:
        die("formato inesperado em " + cfg)
    script(img, ["rm " + cfg])
    put(img, old.replace(b"</config>", line), cfg)
    print("Overlay registrado em", cfg)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--framework=")]
    if len(args) != 1:
        sys.exit(__doc__)
    img = args[0]
    if os.path.basename(img) == "original.img":
        die("nao altere a original.img")
    for t in ("debugfs", "aapt2", "apksigner", "keytool"):
        if not shutil.which(t):
            die("falta " + t + ". Termux: pkg install -y e2fsprogs aapt2 apksigner openjdk-21")
    check(img, "antes de gravar")
    check_apk(img)
    with tempfile.TemporaryDirectory() as tmp:
        partition = "/system/product"
        for part in ("/system/product", "/system/system_ext"):
            for path in overlays(img, part + "/overlay"):
                if not path.endswith(NAME + ".apk") and defines_webview(img, path, tmp):
                    print("Ja define o WebView:", path)
                    if part == "/system/system_ext":   # tem precedencia sobre product
                        partition = part
        dest = f"{partition}/overlay/{NAME}.apk"
        if exists(img, dest):
            print("Overlay ja presente:", dest)
            return
        framework = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--framework=")), None)
        if not framework:
            framework = os.path.join(tmp, "framework-res.apk")
            with open(framework, "wb") as f:
                f.write(dbg(img, "cat /system/framework/framework-res.apk"))
        data = build(framework, tmp)
        make_room(img, len(data))
        put(img, data, dest)
        enable_in_config(img, partition)
    check(img, "depois de gravar")
    print("CONCLUIDO:", dest)

if __name__ == "__main__":
    main()
