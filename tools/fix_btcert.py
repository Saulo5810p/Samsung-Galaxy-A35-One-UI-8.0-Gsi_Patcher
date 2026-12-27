#!/usr/bin/env python3
"""Ajusta o certificado bluetooth do plat_mac_permissions.xml ao do APK da GSI.
Uso: python fix_btcert.py imagem.img vendor_mac_permissions.xml   (altera a imagem)
"""
import io, os, re, shutil, struct, subprocess, sys, tempfile, zipfile
from common import PMP, dbg, die, rewrite

def signer_cert(apk):
    eocd = apk.rfind(b"PK\x05\x06")
    cd = struct.unpack_from("<I", apk, eocd + 16)[0]
    if apk[cd - 16:cd] != b"APK Sig Block 42":
        die("APK do Bluetooth sem assinatura v2/v3")
    size = struct.unpack_from("<Q", apk, cd - 24)[0]
    pos, found = cd - size, {}
    while pos < cd - 24:
        n, ident = struct.unpack_from("<QI", apk, pos)
        found[ident] = apk[pos + 12:pos + 8 + n]
        pos += 8 + n
    def lp(b, o=0):
        n = struct.unpack_from("<I", b, o)[0]
        return b[o + 4:o + 4 + n], o + 4 + n
    for ident in (0x1b93ad61, 0xf05368c0, 0x7109871a):   # v3.1, v3, v2
        if ident in found:
            signer = lp(lp(found[ident])[0])[0]
            signed = lp(signer)[0]
            _, o = lp(signed)                            # pula digests
            return lp(lp(signed, o)[0])[0]
    die("nenhum bloco de assinatura conhecido no APK")

def bluetooth_apk(img, tmp):
    capex = os.path.join(tmp, "bt.capex")
    for name in ("com.android.bt.capex", "com.android.bt.apex"):
        dbg(img, f"dump /system/apex/{name} {capex}")
        if os.path.exists(capex) and os.path.getsize(capex):
            break
    else:
        return None
    z = zipfile.ZipFile(capex)
    if "original_apex" in z.namelist():
        z = zipfile.ZipFile(io.BytesIO(z.read("original_apex")))
    payload = os.path.join(tmp, "payload.img")
    with open(payload, "wb") as f:
        f.write(z.read("apex_payload.img"))
    out = os.path.join(tmp, "out")
    os.mkdir(out)
    with open(payload, "rb") as f:
        head = f.read(1100)
    if head[1080:1082] == b"\x53\xef":
        dbg(payload, f"rdump /app {out}")
    elif head[1024:1028] == b"\xe2\xe1\xf5\xe0":
        if not shutil.which("fsck.erofs"):
            die("o apex e EROFS. Rode: pkg install -y erofs-utils")
        subprocess.run(["fsck.erofs", f"--extract={out}", "--overwrite", payload],
                       check=True, capture_output=True)
    else:
        die("formato do apex_payload.img desconhecido")
    for root, _, files in os.walk(out):
        apks = sorted(f for f in files if f.startswith("Bluetooth") and f.endswith(".apk"))
        if apks:
            apk = apks[0]
            with open(os.path.join(root, apk), "rb") as f:
                return f.read()
    die("nao achei o APK do Bluetooth dentro do apex")

def skip(msg):
    """O Bluetooth nao impede o boot: avisa e segue sem alterar nada."""
    print("[3] Bluetooth NAO corrigido: " + msg)

def fix_bluetooth(img, vendor_xml):
    with tempfile.TemporaryDirectory() as tmp:
        apk = bluetooth_apk(img, tmp)
    if apk is None:
        print("[3] Bluetooth: GSI sem apex com.android.bt, nada a fazer")
        return
    cert = signer_cert(apk).hex().encode()
    old = dbg(img, "cat " + PMP)
    stanza = re.compile(rb'<signer signature="([0-9a-fA-F]+)">\s*<seinfo value="bluetooth"\s*/>')
    found = list(stanza.finditer(old))
    if len(found) != 1:
        return skip(f"esperava 1 signer bluetooth em plat_mac_permissions, achei {len(found)}")
    m = found[0]
    if m[1].lower() == cert:
        print("[3] Bluetooth: certificado ja confere, a causa e outra")
        return
    others = {"plat": old, "vendor": vendor_xml}
    for name in ("system_ext", "product"):
        others[name] = dbg(img, f"cat /system/{name}/etc/selinux/{name}_mac_permissions.xml")
    where = []
    for name, data in others.items():
        for s in re.finditer(rb"<signer\b.*?</signer>", data, re.S):
            if cert in s[0].split(b">")[0].lower():
                info = re.findall(rb'seinfo value="([^"]*)"', s[0])
                where.append(f"{name}: seinfo={b','.join(info).decode()}")
    if where:
        return skip("o certificado do APK ja esta em outro signer (" + "; ".join(where) + ")")
    new = old[:m.start(1)] + cert + old[m.end(1):]
    if len(new) > len(old):
        new = re.sub(rb"<!--.*?-->", b"", new, flags=re.S)
        new = re.sub(rb"\n[ \t]+", b"\n", new)
    if len(new) > len(old):
        return skip("sem espaco no plat_mac_permissions.xml")
    new += b"\n" * (len(old) - len(new))
    rewrite(img, PMP, old, new)
    print("[3] Bluetooth: certificado diferente, plat_mac_permissions.xml corrigido")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[2], "rb") as f:
        fix_bluetooth(sys.argv[1], f.read())
