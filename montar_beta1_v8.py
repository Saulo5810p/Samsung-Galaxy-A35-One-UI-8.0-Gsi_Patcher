#!/usr/bin/env python3
"""Camera: android.scaler.availableStreamUseCases passa de int32 para int64 (como na beta 3).
Uso (dentro da pasta do repositorio): python montar_beta1_v8.py beta1_v7.img beta1_v8.img"""
import os, shutil, struct, sys

if len(sys.argv) != 3:
    sys.exit(__doc__)
src, out = sys.argv[1:]
if not os.path.isfile("tools/common.py"):
    sys.exit("PAROU: rode dentro da pasta do repositorio")
if not os.path.isfile(src) or os.path.exists(out):
    sys.exit("PAROU: a entrada nao existe ou a saida ja existe")
sys.path.insert(0, os.path.abspath("tools"))
from common import dbg, die, rewrite

def patch(data):
    """Devolve a biblioteca com o tipo trocado, ou None se ja for int64."""
    wide = data[4] == 2                      # ELF de 64 ou 32 bits
    fmt, size = ("<Q", 8) if wide else ("<I", 4)
    hits, i = set(), 0
    while (i := data.find(b"availableStreamUseCases\0", i)) >= 0:
        ptr, j = struct.pack(fmt, i), 0      # tabela {nome, tipo}
        while (j := data.find(ptr, j)) >= 0:
            if j % size == 0 and data[j + size] in (1, 3) and data[j + size + 1:j + 2 * size] == bytes(size - 1):
                hits.add(j + size)
            j += 1
        i += 1
    if len(hits) != 1:
        die(f"esperava 1 entrada na tabela, achei {len(hits)}; me envie esta saida")
    k = hits.pop()
    return None if data[k] == 3 else data[:k] + b"\x03" + data[k + 1:]

changes = []
for path in ("/system/lib64/libcamera_metadata.so", "/system/lib/libcamera_metadata.so"):
    old = dbg(src, "cat " + path)
    if old[:4] != b"\x7fELF":
        print("sem", path)
        continue
    new = patch(old)
    if new is None:
        print("ja esta em int64:", path)
    else:
        changes.append((path, old, new))
if not changes:
    die("nada a corrigir")

print("Copiando a imagem...", flush=True)
try:
    shutil.copyfile(src, out)
    for path, old, new in changes:
        rewrite(out, path, old, new)
        print("corrigido:", path)
except BaseException:
    if os.path.exists(out):
        os.remove(out)
    raise
print("CONCLUIDO:", out)
