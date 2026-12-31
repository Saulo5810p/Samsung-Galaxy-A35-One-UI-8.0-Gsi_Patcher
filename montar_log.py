#!/usr/bin/env python3
"""Cria uma copia da GSI corrigida com captura de log, usando o gsi-a35-patcher.
Uso: python montar_log.py saida.img beta1_log.img [PASTA_DO_REPOSITORIO]"""
import glob, os, shutil, subprocess, sys

URL = "https://github.com/Saulo5810p/Samsung-Galaxy-A35-One-UI-8.0-Gsi_Patcher"
XML = "/vendor/etc/selinux/vendor_mac_permissions.xml"

def die(msg):
    sys.exit("PAROU: " + msg)

def is_repo(d):
    return all(os.path.isfile(os.path.join(d, "tools", n))
               for n in ("common.py", "fix_su.py", "fix_init.py"))

def find_repo(given):
    if given:
        if is_repo(given):
            return os.path.abspath(given)
        die("nao achei tools/fix_su.py e tools/fix_init.py em " + given)
    home = os.path.expanduser("~")
    for d in [".", "gsipatch"] + glob.glob(home + "/*") + glob.glob(home + "/*/*"):
        if is_repo(d):
            return os.path.abspath(d)
    print("Repositorio nao encontrado, clonando...", flush=True)
    if not shutil.which("git"):
        die("falta o git: pkg install -y git")
    if subprocess.run(["git", "clone", URL, "gsipatch"]).returncode:
        die("o git clone falhou")
    return os.path.abspath("gsipatch")

def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    src, out = sys.argv[1:3]
    if not os.path.isfile(src):
        die("nao achei " + src + " (rode na pasta onde a imagem esta)")
    if os.path.exists(out):
        die(out + " ja existe; apague ou use outro nome")
    if not shutil.which("debugfs"):
        die("falta o debugfs: pkg install -y e2fsprogs")
    repo = find_repo(sys.argv[3] if len(sys.argv) == 4 else None)
    print("Repositorio:", repo)

    mac = os.path.abspath("mac.xml")
    r = subprocess.run(["su", "-c", "cat " + XML], capture_output=True) if shutil.which("su") else None
    if r is not None and r.returncode == 0 and r.stdout:
        with open(mac, "wb") as f:
            f.write(r.stdout)
    elif not (os.path.isfile(mac) and os.path.getsize(mac)):
        die("nao consegui ler " + XML + " (root negado?)")

    if shutil.disk_usage(os.path.dirname(os.path.abspath(out))).free < os.path.getsize(src) + 100 * 1024 ** 2:
        die("pouco espaco livre para a copia")
    print("Copiando a imagem...", flush=True)
    try:
        shutil.copyfile(src, out)
        for name, args in (("fix_su.py", [out]), ("fix_init.py", [out, mac, "--log"])):
            if subprocess.run([sys.executable, os.path.join(repo, "tools", name), *args]).returncode:
                die("falhou em " + name)
    except BaseException:
        if os.path.exists(out):
            os.remove(out)
        raise

    cat = lambda p: subprocess.run(["debugfs", "-R", "cat " + p, out], capture_output=True).stdout
    if (b"(typepermissive su)" not in cat("/system/etc/selinux/plat_sepolicy.cil")
            or b"/cache/l.txt" not in cat("/system/etc/init/hw/init.rc")):
        os.remove(out)
        die("a conferencia falhou")
    print("CONCLUIDO:", out)

main()
