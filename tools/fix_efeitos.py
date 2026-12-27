#!/usr/bin/env python3
"""EXPERIMENTAL: reativa efeitos de audio e Dolby desligados no build.prop do port.
Uso: python fix_efeitos.py imagem.img
"""
import sys
from common import dbg, die, rewrite

BP = "/system/build.prop"
KEYS = [b"ro.audio.ignore_effects", b"ro.dolby.enabled", b"persist.vendor.dolby.enabled",
        b"persist.audio.dolby.enabled", b"ro.vendor.audio.dolby"]

def novo(old):
    lines, done = old.split(b"\n"), []
    for i, line in enumerate(lines):
        k, _, v = line.partition(b"=")
        if k in KEYS:
            want = b"false" if k == b"ro.audio.ignore_effects" else b"true"
            if v.strip() != want:
                lines[i] = k + b"=" + want
                done.append(lines[i].decode())
    if not done:
        die("nada a mudar no build.prop")
    # o arquivo precisa manter o mesmo tamanho: troca comentarios por espaco livre
    extra = len(b"\n".join(lines)) - len(old)
    i = 0
    while extra > 0 and i < len(lines):
        if lines[i].startswith(b"#"):
            extra -= len(lines[i]) + 1
            del lines[i]
        else:
            i += 1
    if extra > 0:
        die("sem espaco no build.prop")
    body = b"\n".join(lines)
    free = len(old) - len(body)
    if free:
        body += b"\n" + b"#" * (free - 1)
    return body, done

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    old = dbg(sys.argv[1], "cat " + BP)
    if not old:
        die("build.prop ausente")
    body, done = novo(old)
    rewrite(sys.argv[1], BP, old, body)
    print("[efeitos] alterado: " + ", ".join(done))
