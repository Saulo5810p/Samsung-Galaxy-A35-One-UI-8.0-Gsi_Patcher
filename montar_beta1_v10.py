#!/usr/bin/env python3
"""Configuracoes: ManageTrustAgentsPreferenceController.getTrustAgentCount() passa a devolver 0
(na beta 1 ele estoura NullPointerException e fecha a tela).
Uso (dentro da pasta do repositorio): python montar_beta1_v10.py beta1_v9.img beta1_v10.img"""
import hashlib, io, os, shutil, struct, sys, zipfile, zlib

APK = "/system/system_ext/priv-app/Settings/Settings.apk"
CLASS = b"Lcom/android/settings/security/trustagent/ManageTrustAgentsPreferenceController;"
METHOD = b"getTrustAgentCount"

def uleb(d, i):
    r = s = 0
    while True:
        b = d[i]
        i += 1
        r |= (b & 0x7f) << s
        s += 7
        if b < 0x80:
            return r, i

def find_code(d):
    """Posicao do code_item do metodo neste dex, ou None."""
    u32 = lambda o: struct.unpack_from("<I", d, o)[0]
    def string(i):
        o = u32(u32(0x3c) + 4 * i)
        _, o = uleb(d, o)
        return d[o:d.index(b"\0", o)]
    def type_name(i):
        return string(u32(u32(0x44) + 4 * i))
    for k in range(u32(0x60)):
        cd = u32(0x64) + 32 * k
        if type_name(u32(cd)) != CLASS or not u32(cd + 24):
            continue
        o, n = u32(cd + 24), []
        for _ in range(4):
            v, o = uleb(d, o)
            n.append(v)
        for _ in range((n[0] + n[1]) * 2):     # pula os campos
            _, o = uleb(d, o)
        for count in n[2:]:
            idx = 0
            for _ in range(count):
                diff, o = uleb(d, o)
                _, o = uleb(d, o)
                code, o = uleb(d, o)
                idx += diff
                if string(u32(u32(0x5c) + 8 * idx + 4)) == METHOD:
                    return code
    return None

def patch_dex(d, code):
    regs, _, _, tries = struct.unpack_from("<4H", d, code)
    size = struct.unpack_from("<I", d, code + 12)[0]
    if regs < 1 or tries or size < 2:
        sys.exit("PAROU: o metodo nao tem o formato esperado; me envie esta saida")
    body = b"\x12\x00\x0f\x00" + bytes(2 * size - 4)     # const/4 v0,0; return v0; nop...
    new = bytearray(d)
    new[code + 16:code + 16 + 2 * size] = body
    new[12:32] = hashlib.sha1(new[32:]).digest()
    struct.pack_into("<I", new, 8, zlib.adler32(new[12:]))
    return bytes(new)

def patch_apk(apk):
    z = zipfile.ZipFile(io.BytesIO(apk))
    for info in z.infolist():
        if not (info.filename.startswith("classes") and info.filename.endswith(".dex")):
            continue
        dex = z.read(info)
        code = find_code(dex)
        if code is None:
            continue
        if info.compress_type != zipfile.ZIP_STORED:
            sys.exit(f"PAROU: {info.filename} esta comprimido no APK; me envie esta saida")
        new = patch_dex(dex, code)
        h = info.header_offset
        start = h + 30 + sum(struct.unpack_from("<2H", apk, h + 26))
        assert apk[start:start + len(dex)] == dex
        out = bytearray(apk)
        out[start:start + len(new)] = new
        # CRC novo no cabecalho local e no diretorio central (o ART usa para descartar o odex)
        crc = struct.pack("<I", zlib.crc32(new))
        if struct.unpack_from("<I", apk, h + 14)[0] == info.CRC:
            out[h + 14:h + 18] = crc
        name = info.filename.encode()
        c = z.start_dir
        while apk[c:c + 4] == b"PK\x01\x02":
            n, e, m = struct.unpack_from("<3H", apk, c + 28)
            if apk[c + 46:c + 46 + n] == name:
                out[c + 16:c + 20] = crc
                break
            c += 46 + n + e + m
        out = bytes(out)
        assert zipfile.ZipFile(io.BytesIO(out)).read(info.filename) == new
        print("metodo corrigido em", info.filename)
        return out
    sys.exit("PAROU: nao achei o metodo no APK; me envie esta saida")

def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1:]
    if not os.path.isfile("tools/common.py"):
        sys.exit("PAROU: rode dentro da pasta do repositorio")
    if not os.path.isfile(src) or os.path.exists(out):
        sys.exit("PAROU: a entrada nao existe ou a saida ja existe")
    sys.path.insert(0, os.path.abspath("tools"))
    from common import dbg, die, rewrite
    old = dbg(src, "cat " + APK)
    if old[:2] != b"PK":
        die("nao li " + APK)
    new = patch_apk(old)
    print("Copiando a imagem...", flush=True)
    try:
        shutil.copyfile(src, out)
        rewrite(out, APK, old, new)
    except BaseException:
        if os.path.exists(out):
            os.remove(out)
        raise
    print("CONCLUIDO:", out)

if __name__ == "__main__":
    main()
