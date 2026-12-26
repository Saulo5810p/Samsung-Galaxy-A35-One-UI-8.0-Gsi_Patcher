#!/usr/bin/env python3
"""Comenta, na GSI ext4, regras genfscon que conflitam com o vendor.
Uso: python fix_genfscon.py vendor.cil system.img            (so lista)
     python fix_genfscon.py vendor.cil system.img --aplicar  (altera a imagem)
"""
import mmap, re, sys

RULE = re.compile(rb'\(genfscon[ \t]+(\S+)[ \t]+("[^"\n]*"|\S+)[ \t]+(?:[a-z_]+[ \t]+)?\(([^\n]*)')

def parse(m):
    key = (m[1], m[2].strip(b'"'))
    ctx = b" ".join(m[3].split()).rstrip(b") ")
    return key, ctx

if len(sys.argv) < 3:
    sys.exit(__doc__)
apply = "--aplicar" in sys.argv

vendor = {}
with open(sys.argv[1], "rb") as f:
    for line in f:
        m = RULE.match(line.strip())
        if m:
            k, c = parse(m)
            vendor[k] = c
if not vendor:
    sys.exit("Nenhuma regra genfscon lida do vendor. Confira o arquivo.")

with open(sys.argv[2], "r+b" if apply else "rb") as f:
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_WRITE if apply else mmap.ACCESS_READ)
    if mm[1080:1082] != b"\x53\xef":
        sys.exit("A imagem nao e ext4 crua. Nada foi alterado.")
    hits = []
    for m in RULE.finditer(mm):
        if m.start() and mm[m.start() - 1:m.start()] != b"\n":
            continue  # ja comentada ou nao esta no inicio da linha
        k, c = parse(m)
        if k in vendor and vendor[k] != c:
            hits.append((m.start(), m[0]))
    for off, txt in hits:
        print(off, txt.decode(errors="replace"))
        if apply:
            mm[off:off + 1] = b";"
    if apply:
        mm.flush()
    print(len(hits), "conflito(s)", "comentado(s)" if apply else "encontrado(s)")
