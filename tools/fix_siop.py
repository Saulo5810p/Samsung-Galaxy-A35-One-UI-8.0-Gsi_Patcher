#!/usr/bin/env python3
"""Aponta o floating_feature.xml da GSI para a politica termica do Galaxy A35.
Uso: python fix_siop.py saida.img
Altera a imagem informada: nunca passe a original.img.
"""
import io, re, sys, zipfile
from common import dbg, die, rewrite

FF = "/system/etc/floating_feature.xml"
APK = ("/system/priv-app/SamsungDeviceHealthManagerService/"
       "SamsungDeviceHealthManagerService.apk")
POLICY = b"siop_a35x_s5e8835"
TAG = b"SEC_FLOATING_FEATURE_SYSTEM_CONFIG_SIOP_POLICY_FILENAME"
LINE = re.compile(rb"<" + TAG + rb">([^<\r\n]*)</" + TAG + rb">")

def check_apk(img):
    """A politica do A35 precisa existir dentro do APK desta GSI."""
    try:
        names = zipfile.ZipFile(io.BytesIO(dbg(img, "cat " + APK))).namelist()
    except zipfile.BadZipFile:
        die("nao consegui ler o APK do servico termico")
    if "res/raw/" + POLICY.decode() + ".xml" not in names:
        die("o APK desta GSI nao traz a politica " + POLICY.decode())

def patched(old):
    found = list(LINE.finditer(old))
    if len(found) != 1:
        die(f"esperava 1 linha da politica termica, achei {len(found)}")
    m = found[0]
    value = m.group(1)
    if value == POLICY:
        return value, old
    diff = len(value) - len(POLICY)
    head = old[:m.start()] + b"<" + TAG + b">" + POLICY + b"</" + TAG + b">"
    tail = old[m.end():]
    if diff >= 0:       # completa com espacos depois da tag: mesmo tamanho
        return value, head + b" " * diff + tail
    spaces = len(tail) - len(tail.lstrip(b" "))
    if -diff > spaces:
        die("sem espaco para gravar o nome da politica")
    return value, head + tail[-diff:]

def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    img = sys.argv[1]
    old = dbg(img, "cat " + FF)
    if not old:
        die(FF + " nao encontrado (a GSI e Samsung One UI?)")
    check_apk(img)
    value, new = patched(old)
    if new == old:
        print("[termico] a imagem ja usa", POLICY.decode())
        return
    rewrite(img, FF, old, new)
    print("[termico] politica:", value.decode(errors="replace"), "->", POLICY.decode())

if __name__ == "__main__":
    main()
