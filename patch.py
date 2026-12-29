#!/usr/bin/env python3
"""Gera uma copia corrigida de uma GSI ext4 para o Galaxy A35.
Uso: python patch.py original.img saida.img [--log | --log-reboot] [--manter-vaultkeeper] [--bt-audio] [--desativar=PACOTE] [--diag] [--efeitos] [--termico] [--pular-setup]
  --log:        grava logcat/dmesg em /cache (sem reiniciar)
  --log-reboot: o mesmo, e reinicia no recovery apos 120 s (boot travado)
  --termico:    usa a politica termica do A35 (GSIs Samsung One UI)
  --pular-setup: marca o setup inicial como concluido (use se remover os SetupWizard)
Os arquivos do vendor sao lidos do aparelho (root) para a pasta vendor/.
"""
import os, shutil, subprocess, sys

BASE = os.path.dirname(os.path.abspath(__file__))
FILES = {"vendor.cil": "/vendor/etc/selinux/vendor_sepolicy.cil",
         "vendor_mac_permissions.xml": "/vendor/etc/selinux/vendor_mac_permissions.xml"}

def sh(cmd):
    return subprocess.run(cmd, capture_output=True)

def unmount_filtered(folder):
    """Num sistema ja corrigido, o XML do vendor esta coberto pelo filtrado."""
    xml = FILES["vendor_mac_permissions.xml"]
    if xml.encode() not in sh(["su", "-mm", "-c", "cat /proc/mounts"]).stdout:
        return
    print("XML do vendor filtrado em uso: desmontando ate o proximo reinicio")
    if sh(["su", "-mm", "-c", "umount " + xml]).returncode:
        sys.exit("Nao consegui desmontar " + xml)
    cached = os.path.join(folder, "vendor_mac_permissions.xml")
    if os.path.exists(cached):
        os.remove(cached)

def vendor_files():
    folder = os.path.join(BASE, "vendor")
    os.makedirs(folder, exist_ok=True)
    unmount_filtered(folder)
    paths = []
    for name, remote in FILES.items():
        path = os.path.join(folder, name)
        if not os.path.isfile(path) or not os.path.getsize(path):
            if sh(["getprop", "ro.gsid.image_running"]).stdout.strip() == b"1":
                sys.exit("Voce esta dentro da GSI. Volte ao sistema original para extrair o vendor.")
            data = sh(["su", "-c", "cat " + remote]).stdout
            if not data:
                sys.exit("Nao consegui ler " + remote + " (root negado?)")
            with open(path, "wb") as f:
                f.write(data)
        paths.append(path)
    return paths

def tool(name, *args):
    cmd = [sys.executable, os.path.join(BASE, "tools", name), *args]
    if subprocess.run(cmd).returncode:
        raise SystemExit(f"Falhou em {name}.")

def main():
    flags = [a for a in sys.argv[1:] if a in ("--log", "--log-reboot", "--manter-vaultkeeper", "--bt-audio", "--diag", "--efeitos", "--termico", "--pular-setup")
             or a.startswith("--desativar=")]
    args = [a for a in sys.argv[1:] if a not in flags]
    if len(args) != 2:
        sys.exit(__doc__)
    src, out = args
    if not shutil.which("debugfs"):
        sys.exit("Falta o debugfs. No Termux: pkg install -y e2fsprogs")
    with open(src, "rb") as f:
        if f.read(1082)[1080:] != b"\x53\xef":
            sys.exit("A imagem nao e ext4 crua (sparse ou erofs). Nada foi feito.")
    if os.path.exists(out) and os.path.samefile(src, out):
        sys.exit("A saida precisa ser diferente da original.")
    if b"u:r:su:s0" in sh(["debugfs", "-R", "cat /system/etc/init/hw/init.rc", src]).stdout:
        sys.exit("A imagem de entrada ja tem patch no init.rc. Use a original.")
    cil, xml = vendor_files()
    tool("fix_init.py", "--checar", xml)
    print("Copiando a imagem...", flush=True)
    shutil.copyfile(src, out)
    try:
        tool("fix_genfscon.py", cil, out, "--aplicar")
        tool("fix_btcert.py", out, xml)
        tool("fix_su.py", out)
        tool("fix_init.py", out, xml, *[a for a in flags if a not in ("--efeitos", "--termico")])
        if "--efeitos" in flags:
            tool("fix_efeitos.py", out)
        if "--termico" in flags:
            tool("fix_siop.py", out)
    except BaseException:
        os.remove(out)   # nunca deixar uma imagem pela metade
        raise
    print("CONCLUIDO:", out)

main()
