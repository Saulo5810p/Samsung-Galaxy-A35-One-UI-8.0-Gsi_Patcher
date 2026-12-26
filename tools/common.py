"""Funcoes compartilhadas: ler e regravar arquivos dentro da imagem ext4."""
import struct, subprocess, sys

SEL = "/system/etc/selinux/"
RC = "/system/etc/init/hw/init.rc"
PMP = SEL + "plat_mac_permissions.xml"
VMP = "/vendor/etc/selinux/vendor_mac_permissions.xml"

def die(msg):
    sys.exit("PAROU: " + msg + "\nNao use a imagem de saida.")

def dbg(img, cmd):
    return subprocess.run(["debugfs", "-R", cmd, img], capture_output=True).stdout

def rewrite(img, path, old, new):
    """Grava new (mesmo tamanho de old) nos blocos do proprio arquivo."""
    assert len(old) == len(new)
    with open(img, "r+b") as f:
        f.seek(1024)
        bs = 1024 << struct.unpack_from("<I", f.read(1024), 24)[0]
        blocks = [int(x) for x in dbg(img, "blocks " + path).split()][:(len(old) + bs - 1) // bs]
        cur = b""
        for b in blocks:
            f.seek(b * bs)
            cur += f.read(bs)
        if cur[:len(old)] != old:
            die("mapa de blocos nao confere em " + path)
        for i, b in enumerate(blocks):
            f.seek(b * bs)
            f.write(new[i * bs:(i + 1) * bs])
    if dbg(img, "cat " + path) != new:
        die("conferencia falhou em " + path)
