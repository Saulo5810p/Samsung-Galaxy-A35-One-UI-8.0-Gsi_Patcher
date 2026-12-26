#!/usr/bin/env python3
"""Cria uma copia da GSI (ext4) sem as pastas dos apps listados. A imagem de entrada nao muda.
Uso: python debloat.py system.img debloated.img apps.txt
apps.txt: um caminho de .apk por linha (linhas vazias e com # sao ignoradas).
Para cada APK em app/<Nome>/ ou priv-app/<Nome>/, remove a pasta <Nome> inteira.
Apaga a entrada da pasta e zera os inodes de tudo que havia nela, para nada
aparecer solto em leitores de .img. Os blocos de dados NAO sao liberados (imagens
com blocos compartilhados podem usa-los em outros arquivos): o tamanho nao muda.
"""
import os, posixpath, re, shutil, subprocess, sys, tempfile

def dbg(img, cmd, write=False):
    r = subprocess.run(["debugfs"] + (["-w"] if write else []) + ["-R", cmd, img],
                       capture_output=True, text=True, errors="replace")
    return r.stdout, r.stderr

def exists(img, path):
    return "Inode:" in dbg(img, "stat " + path)[0]

def tree(img, ino):
    """Lista os inodes da pasta e de tudo que ha nela (filhos primeiro)."""
    found = []
    for line in dbg(img, f"ls -p <{ino}>")[0].splitlines():
        p = line.split("/")
        if len(p) < 7 or p[5] in (".", "..") or p[1] == "0":
            continue
        child, mode = int(p[1]), int(p[2], 8)
        if mode & 0o170000 == 0o040000:
            found += tree(img, child)
        elif "Links: 1 " in dbg(img, f"stat <{child}>")[0]:   # poupa hard links
            found.append(child)
    return found + [ino]

def number(img, path, pattern):
    return int(re.search(pattern, dbg(img, "stat " + path)[0])[1])

if len(sys.argv) != 4:
    sys.exit(__doc__)
src, out, lst = sys.argv[1:]
if os.path.exists(out) and os.path.samefile(src, out):
    sys.exit("A saida precisa ser diferente da entrada.")
with open(lst, encoding="utf-8-sig") as f:
    apps = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
bad = [a for a in apps if not (a.startswith("/") and a.endswith(".apk") and " " not in a)]
if bad:
    sys.exit("Linhas invalidas na lista: " + ", ".join(bad))

print("Copiando a imagem...")
shutil.copyfile(src, out)
done, missing = 0, []
for apk in apps:
    if not exists(out, apk):
        missing.append(apk)
        continue
    folder = posixpath.dirname(apk)
    # nunca remover app/ ou priv-app/ em si: so uma subpasta direta delas
    if posixpath.basename(posixpath.dirname(folder)) not in ("app", "priv-app"):
        sys.exit(f"PAROU: {apk} nao esta em app/<Nome>/ ou priv-app/<Nome>/\nNao use {out}.")
    parent = posixpath.dirname(folder)
    inodes = tree(out, number(out, folder, r"Inode: (\d+)"))
    links = number(out, parent, r"Links: (\d+)")
    cmds = [f"unlink {folder}"]
    for ino in inodes:
        cmds += [f"clri <{ino}>", f"freei <{ino}>"]
    cmds.append(f"set_inode_field {parent} links_count {links - 1}")
    with tempfile.NamedTemporaryFile("w", suffix=".cmds") as f:
        f.write("\n".join(cmds) + "\n")
        f.flush()
        err = subprocess.run(["debugfs", "-w", "-f", f.name, out],
                             capture_output=True, text=True, errors="replace").stderr
    if exists(out, folder) or any(number(out, f"<{i}>", r"Links: (\d+)") for i in inodes):
        sys.exit(f"PAROU: nao consegui remover {folder}\n{err}\nNao use {out}.")
    print("  removida:", folder)
    done += 1
print(f"CONCLUIDO: {out} | removidos: {done} | nao encontrados: {len(missing)}")
for m in missing:
    print("  nao encontrado:", m)
