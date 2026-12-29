#!/usr/bin/env python3
"""Grava apps como apps de sistema DENTRO da imagem informada (altera a propria imagem).
Uso: python bonus/adicionar_system_apps.py saida.img [bonus/apps_sistema.txt]
Rode depois do patch.py e ANTES do debloat.py. Nunca use a original.img.
Se algo falhar, gere a saida.img de novo com o patch.py.
"""
import io, os, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ABIS = {"arm64-v8a": "arm64", "armeabi-v7a": "arm"}
LABEL = b"u:object_r:system_file:s0\0"
MARGIN = 64 * 1024 * 1024

def die(msg):
    sys.exit("PAROU: " + msg)

def run(*cmd):
    return subprocess.run(cmd, capture_output=True)

def dbg(img, cmd):
    return run("debugfs", "-R", cmd, img).stdout

def exists(img, path):
    return b"Inode:" in dbg(img, "stat " + path)

def script(img, commands):
    with tempfile.NamedTemporaryFile("w", suffix=".cmds") as f:
        f.write("\n".join(commands) + "\n")
        f.flush()
        return run("debugfs", "-w", "-f", f.name, img)

def check(img, when):
    r = run("e2fsck", "-fn", img)
    if r.returncode:
        die(f"e2fsck apontou erros {when}. Se ja rodou o debloat, gere a imagem de novo.\n"
            + r.stdout.decode(errors="replace")[-600:])

def info(img):
    out = run("dumpe2fs", "-h", img).stdout.decode(errors="replace")
    return {k.strip(): v.strip() for k, _, v in
            (line.partition(":") for line in out.splitlines())}

def make_room(img, need):
    i = info(img)
    bs, free = int(i["Block size"]), int(i["Free blocks"])
    missing = need + MARGIN - free * bs
    if missing <= 0:
        return
    size = int(i["Block count"]) * bs + (missing // (1 << 20) + 64) * (1 << 20)
    print(f"Aumentando a imagem para {size >> 20} MB...")
    with open(img, "r+b") as f:
        f.truncate(size)
    r = run("resize2fs", img)
    if r.returncode:
        die("resize2fs falhou:\n" + r.stderr.decode(errors="replace"))

def put(img, data, dest):
    """Cria o arquivo dest (e as pastas) com dono root e rotulo system_file."""
    parts = dest.strip("/").split("/")
    with tempfile.TemporaryDirectory() as tmp:
        src, lab = os.path.join(tmp, "data"), os.path.join(tmp, "label")
        for path, content in ((src, data), (lab, LABEL)):
            with open(path, "wb") as f:
                f.write(content)
        cmds, cur = [], ""
        for name in parts[:-1]:
            cur += "/" + name
            if not exists(img, cur):
                cmds += [f"mkdir {cur}",
                         f"set_inode_field {cur} mode 040755",
                         f"ea_set -f {lab} {cur} security.selinux"]
        if cmds:
            script(img, cmds)
        script(img, [f"cd {cur or '/'}",
                     f"write {src} {parts[-1]}",
                     f"set_inode_field {parts[-1]} mode 0100644",
                     f"set_inode_field {parts[-1]} uid 0",
                     f"set_inode_field {parts[-1]} gid 0",
                     f"ea_set -f {lab} {parts[-1]} security.selinux"])
    if dbg(img, "cat " + dest) != data:
        die("conferencia falhou em " + dest)
    if b"system_file" not in dbg(img, f"ea_get {dest} security.selinux"):
        die("rotulo SELinux nao gravado em " + dest)

def check_multiarch(src, abis):
    """multiArch=true sem libs de 32 E 64 bits: o PackageManager recusa o app."""
    if not abis or {"arm64-v8a", "armeabi-v7a"} <= abis:
        return
    if not shutil.which("aapt2"):
        die("instale o aapt2 para conferir o multiArch de " + src)
    r = run("aapt2", "dump", "xmltree", "--file", "AndroidManifest.xml", src)
    if r.returncode:
        die("aapt2 falhou em " + src)
    if re.search(rb"android:multiArch\([^)]*\)=(true|\(type 0x12\)0xffffffff)", r.stdout):
        die(src + " declara multiArch=true e nao tem libs de 32 e 64 bits: o Android nao "
            "instala. Use um APK com as duas ou mude multiArch para false.")

def native_libs(src, data, dest):
    """App de sistema nao extrai libs no boot: as comprimidas vao para lib/<abi>/."""
    out, abis = [], set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for e in z.infolist():
            p = e.filename.split("/")
            if len(p) == 3 and p[0] == "lib" and p[2].endswith(".so"):
                abis.add(p[1])
                if e.compress_type != zipfile.ZIP_STORED and p[1] in ABIS:
                    out.append((f"{os.path.dirname(dest)}/lib/{ABIS[p[1]]}/{p[2]}", z.read(e)))
    if abis and "arm64-v8a" not in abis:
        die(dest + " nao tem bibliotecas arm64-v8a (tem: " + ", ".join(sorted(abis)) + ")")
    if abis and "armeabi-v7a" not in abis:
        print("  AVISO: sem libs de 32 bits; apps de 32 bits nao poderao usar este APK.")
    check_multiarch(src, abis)
    return out

def read_list(path):
    items = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            p = line.split()
            if (len(p) != 2 or not p[1].startswith("/system/") or not p[1].endswith(".apk")
                    or ".." in p[1]):
                die("linha invalida (use: origem /system/.../Nome.apk): " + line)
            src = os.path.join(ROOT, p[0])
            if not os.path.isfile(src):
                die("APK nao encontrado: " + src)
            items.append((src, p[1]))
    return items

def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    img = sys.argv[1]
    if os.path.basename(img) == "original.img":
        die("nao altere a original.img")
    lst = sys.argv[2] if len(sys.argv) == 3 else os.path.join(ROOT, "bonus", "apps_sistema.txt")
    files = []
    for src, dest in read_list(lst):
        with open(src, "rb") as f:
            data = f.read()
        if exists(img, dest):
            if dbg(img, "cat " + dest) == data:
                print("  ja presente:", dest)
                continue
            die("ja existe outro arquivo em " + dest)
        files += [(dest, data)] + native_libs(src, data, dest)
    if not files:
        return
    check(img, "antes de gravar")
    make_room(img, sum(len(d) for _, d in files))
    if int(info(img)["Free inodes"]) < len(files) + 16:
        die("a imagem nao tem inodes livres suficientes")
    for dest, data in files:
        put(img, data, dest)
        print(f"  gravado: {dest} ({len(data) >> 10} KB)")
    check(img, "depois de gravar")
    print("CONCLUIDO:", img)

if __name__ == "__main__":
    main()
