#!/usr/bin/env python3
"""Depois do debloat sem GmsCore: remove split-permissions que citam permissoes do GmsCore.
Sem isso o system_server cai no boot ("Unknown source permission ... in split permissions").
Altera a propria imagem, sem mudar o tamanho de nenhum arquivo.
Uso: python bonus/fix_gms_split.py final.img
"""
import os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from common import dbg, die, rewrite

FOLDERS = [p + "/etc/" + d for p in ("/system", "/system/product", "/system/system_ext")
           for d in ("permissions", "sysconfig")]
BLOCK = re.compile(rb'<split-permission\b[^>]*?\bname="com\.google\.android\.gms\.[^"]*"'
                   rb'[^>]*?(?:/>|>.*?</split-permission>)', re.S)

def names(img, folder):
    for line in dbg(img, "ls -p " + folder).decode(errors="replace").splitlines():
        p = line.split("/")
        if len(p) > 6 and p[1] != "0" and p[5] not in (".", ".."):
            yield p[5]

def blank(match):
    return re.sub(rb"[^\r\n]", b" ", match[0])   # mesmo tamanho, mesmas linhas

def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    img = sys.argv[1]
    if os.path.basename(img) == "original.img":
        die("nao altere a original.img")
    if b"Inode:" in dbg(img, "stat /system/product/priv-app/GmsCore"):
        print("GmsCore presente: nada a fazer.")
        return
    total = 0
    for folder in FOLDERS:
        for name in names(img, folder):
            if not name.endswith(".xml"):
                continue
            path = f"{folder}/{name}"
            old = dbg(img, "cat " + path)
            new, n = BLOCK.subn(blank, old)
            if n:
                rewrite(img, path, old, new)
                print(f"  {path}: {n} bloco(s) removido(s)")
                total += n
    print(f"CONCLUIDO: {total} bloco(s)")
    fused = [f"{f}/{n}" for f in ("/system/priv-app", "/system/product/priv-app",
                                  "/system/system_ext/priv-app", "/system/app")
             for n in names(img, f) if "fused" in n.lower()]
    print("Provedor de localizacao sem Google:", ", ".join(fused) or
          "NAO ENCONTRADO (o boot pode falhar no servico de localizacao)")

if __name__ == "__main__":
    main()
