#!/usr/bin/env python3
"""Gera uma copia da GSI Android 13 Beta 1 ajustada para vendor/VNDK 33.
Uso: python fix_a13beta1.py beta1.img beta3.img saida.img
As imagens de entrada nao sao alteradas. Faz 3 mudancas (e no fim encolhe a imagem ao minimo):
  1. adiciona /system/etc/selinux/mapping/33.0.cil (da beta 3)
  2. troca o VNDK "current" (vTiramisu) pelo da beta 3 (v33)
  3. muda ro.build.version.sdk de 32 para 33 (o VNDK v33 exige)
"""
import io, os, re, shutil, subprocess, sys, tempfile, zipfile

MAP_DIR = "/system/etc/selinux/mapping"
MAP = MAP_DIR + "/33.0.cil"
APEX = "/system/apex/com.android.vndk.current.apex"
PROP = "/system/build.prop"

def die(msg):
    sys.exit("PAROU: " + msg)

def run(*cmd):
    return subprocess.run(cmd, capture_output=True)

def dbg(img, cmd):
    return run("debugfs", "-R", cmd, img).stdout

def apex_name(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            m = re.search(rb"com\.android\.vndk\.v\w+", z.read("apex_manifest.pb"))
        return m.group().decode() if m else "desconhecido"
    except (zipfile.BadZipFile, KeyError):
        return "ilegivel"

def check_ext4(img):
    with open(img, "rb") as f:
        if f.read(1082)[1080:] != b"\x53\xef":
            die(img + " nao e ext4 crua.")

def fsck(img, *args):
    r = run("e2fsck", "-f", *args, img)
    if r.returncode not in (0, 1):
        die("e2fsck falhou:\n" + (r.stdout + r.stderr).decode(errors="replace")[-800:])

def filter_mapping(img, mapping):
    """Tira do mapping os tipos que a politica da imagem antiga nao declara."""
    text = mapping
    for f in ("/system/etc/selinux/plat_sepolicy.cil",
              "/system/system_ext/etc/selinux/system_ext_sepolicy.cil",
              "/system/product/etc/selinux/product_sepolicy.cil"):
        text += b"\n" + dbg(img, "cat " + f)
    known = set(re.findall(rb"^\((?:type|typeattribute|typealias) ([^\s()]+)\)", text, re.M))
    if len(known) < 500:
        die("nao consegui ler a politica SELinux da 1a imagem")
    removed = set()
    def fix(m):
        names = m.group(2).split()
        keep = [n for n in names if n in known]
        removed.update(set(names) - set(keep))
        if len(keep) == len(names):
            return m.group(0)
        if not keep:
            return b""
        return b"(typeattributeset " + m.group(1) + b" (" + b" ".join(keep) + b"))"
    out = re.sub(rb"^\(typeattributeset (\S+) \(([^()]*)\)\)", fix, mapping, flags=re.M)
    print("Tipos retirados do 33.0.cil:", len(removed))
    for n in sorted(removed):
        print("  " + n.decode())
    return out

def grow(img):
    print("Aumentando a imagem...", flush=True)
    with open(img, "r+b") as f:
        f.truncate(os.path.getsize(img) + 800 * (1 << 20))
    fsck(img, "-y")
    r = run("resize2fs", img)
    if r.returncode:
        die("resize2fs falhou:\n" + r.stderr.decode(errors="replace"))
    if b"shared_blocks" in run("dumpe2fs", "-h", img).stdout:
        print("Separando blocos compartilhados (demora)...", flush=True)
        fsck(img, "-y", "-E", "unshare_blocks")

def put(img, data, dest, label_from, tmp):
    """Grava data em dest, com o mesmo rotulo SELinux de label_from."""
    src, lab = os.path.join(tmp, "data"), os.path.join(tmp, "label")
    if os.path.exists(lab):
        os.remove(lab)
    dbg(img, f"ea_get -f {lab} {label_from} security.selinux")
    if not os.path.isfile(lab) or not os.path.getsize(lab):
        die("nao li o rotulo SELinux de " + label_from)
    with open(lab, "rb") as f:
        label = f.read()
    with open(src, "wb") as f:
        f.write(data)
    folder, name = os.path.split(dest)
    cmds = [f"cd {folder}"]
    if b"Inode:" in dbg(img, "stat " + dest):
        cmds.append(f"rm {name}")
    cmds += [f"write {src} {name}",
             f"set_inode_field {name} mode 0100644",
             f"set_inode_field {name} uid 0",
             f"set_inode_field {name} gid 0",
             f"ea_set -f {lab} {name} security.selinux"]
    cmdfile = os.path.join(tmp, "cmds")
    with open(cmdfile, "w") as f:
        f.write("\n".join(cmds) + "\n")
    run("debugfs", "-w", "-f", cmdfile, img)
    if dbg(img, "cat " + dest) != data:
        die("conferencia falhou em " + dest)
    check = os.path.join(tmp, "check")
    dbg(img, f"ea_get -f {check} {dest} security.selinux")
    with open(check, "rb") as f:
        if f.read() != label:
            die("rotulo SELinux errado em " + dest)
    os.remove(check)
    print("  gravado:", dest)

def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    old, new, out = sys.argv[1:]
    for tool in ("debugfs", "e2fsck", "resize2fs", "dumpe2fs"):
        if not shutil.which(tool):
            die("falta " + tool + ". No Termux: pkg install -y e2fsprogs")
    for img in (old, new):
        if not os.path.isfile(img):
            die("nao achei " + img)
        check_ext4(img)
    if os.path.exists(out):
        die(out + " ja existe; apague ou use outro nome.")

    mapping = dbg(new, "cat " + MAP)
    apex = dbg(new, "cat " + APEX)
    prop = dbg(old, "cat " + PROP)
    if not mapping:
        die("a 2a imagem nao tem " + MAP)
    if apex_name(apex) != "com.android.vndk.v33":
        die("o VNDK da 2a imagem e " + apex_name(apex) + ", esperado v33")
    if dbg(old, "cat " + MAP):
        die("a 1a imagem ja tem o 33.0.cil")
    if apex_name(dbg(old, "cat " + APEX)) != "com.android.vndk.vTiramisu":
        die("a 1a imagem nao tem o VNDK vTiramisu")
    if b"\nro.build.version.sdk=32\n" not in prop:
        die("nao achei ro.build.version.sdk=32 no build.prop")
    prop = prop.replace(b"\nro.build.version.sdk=32\n", b"\nro.build.version.sdk=33\n")

    mapping = filter_mapping(old, mapping)

    print("Copiando a imagem...", flush=True)
    shutil.copyfile(old, out)
    try:
        grow(out)
        with tempfile.TemporaryDirectory() as tmp:
            put(out, mapping, MAP, MAP_DIR + "/32.0.cil", tmp)
            put(out, apex, APEX, APEX, tmp)
            put(out, prop, PROP, PROP, tmp)
        print("Encolhendo a imagem...", flush=True)
        fsck(out, "-y")
        if run("resize2fs", "-M", out).returncode:
            die("resize2fs -M falhou")
        info = run("dumpe2fs", "-h", out).stdout.decode()
        def field(name):
            return int(re.search(name + r":\s+(\d+)", info).group(1))
        os.truncate(out, field("Block count") * field("Block size"))
        r = run("e2fsck", "-fn", out)
        if r.returncode:
            die("e2fsck final apontou erros:\n" + r.stdout.decode(errors="replace")[-800:])
    except BaseException:
        os.remove(out)   # nunca deixar uma imagem pela metade
        raise
    print("CONCLUIDO:", out)
    print(f"Tamanho: original {os.path.getsize(old)} bytes, novo {os.path.getsize(out)} bytes")

main()
