#!/usr/bin/env python3
"""Libera o dominio su numa GSI "user", para os comandos do init.rc funcionarem.
Abre espaco tirando espacos sobrando de regras "allow"; o tamanho nao muda.
Uso: python fix_su.py imagem.img   (altera a imagem)
"""
import re, sys
from common import SEL, dbg, die, rewrite

CIL = SEL + "plat_sepolicy.cil"
RULES = (b"(typepermissive su)\n"
         b"(allow init su (process (transition siginh rlimitinh)))\n"
         b"(allow init shell_exec (file (read open getattr map execute)))\n")

def main(img):
    old = dbg(img, "cat " + CIL)
    if not re.search(rb"^\(type su\)", old, re.M):
        die("a GSI nao tem o tipo su")
    if re.search(rb"^\(typepermissive su\)", old, re.M):
        print("[su] ja e permissivo, nada a fazer")
        return
    lines = old.split(b"\n")
    need, saved = len(RULES) + 1, 0
    for i, line in enumerate(lines):
        if saved >= need:
            break
        if line.startswith(b"(allow ") and b'"' not in line:
            short = line.replace(b" (", b"(").replace(b") ", b")")
            saved += len(line) - len(short)
            lines[i] = short
    if saved < need:
        die("sem espaco no plat_sepolicy.cil")
    new = b"\n".join(lines)
    if not new.endswith(b"\n"):
        new += b"\n"
    new += RULES
    new += b"\n" * (len(old) - len(new))
    rewrite(img, CIL, old, new)
    print("[su] regras adicionadas ao plat_sepolicy.cil")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
