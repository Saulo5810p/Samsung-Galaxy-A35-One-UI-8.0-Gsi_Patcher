#!/usr/bin/env python3
"""Grava no init.rc o filtro do vendor_mac_permissions e, se pedido, a captura de log.
Uso: python fix_init.py imagem.img vendor_mac_permissions.xml [--log | --log-reboot] [--manter-vaultkeeper] [--bt-audio]
     python fix_init.py --checar vendor_mac_permissions.xml     (so valida o XML)
"""
import re, sys
from common import RC, SEL, VMP, dbg, die, rewrite

SED = (r"s#<signer signature=.[0-9a-fA-F]*.><allow-all/><package [^>]*>"
       r"<seinfo [^>]*/></package></signer>##g")

APC = "/vendor/etc/audio_policy_configuration.xml"
# inclui o modulo "bluetooth" (A2DP por software) que o vendor deixa de fora
# aspas: o init nao trata escapes dentro de "...", por isso o href usa '\''
BTA = (r"s#</modules>#<xi:include href='\''bluetooth_audio_policy_configuration.xml'\''/></modules>#")

def check_macperm(xml):
    data = open(xml, "rb").read()
    fixed, n = re.subn(SED[2:-3].encode(), b"", data)
    for s in re.findall(rb"<signer .*?</signer>", fixed, re.S):
        rest = re.sub(rb"<package .*?</package>", b"", s, flags=re.S)
        if b"<seinfo" not in rest:     # o Android 17 ignora <package>
            die("ha stanza invalida que o filtro nao cobre; me envie o XML")
    print(f"[2] mac_permissions do vendor: {n} stanza(s) a remover no boot")
    return n, fixed

def fix_init(img, macfix, log, reboot, vk=True, bt=False):
    if not (macfix or log or vk or bt):
        return
    if (macfix or log or bt) and not re.search(rb"^\(type su\)", dbg(img, "cat " + SEL + "plat_sepolicy.cil"), re.M):
        die("a GSI nao tem o dominio su (build user?); este patch nao serve")
    new_rc = "on post-fs-data\n" if macfix or log or bt else ""
    if macfix:
        new_rc += (f"    exec u:r:su:s0 root -- /system/bin/sh -c \"sed '{SED}' {VMP}>/dev/mac.xml&&"
                   "chmod 644 /dev/mac.xml&&chcon u:object_r:vendor_configs_file:s0 /dev/mac.xml&&"
                   f"mount -o bind /dev/mac.xml {VMP}&&echo macfix ok>/dev/kmsg\"\n")
    if bt:
        new_rc += (f"    exec u:r:su:s0 root -- /system/bin/sh -c \"sed '{BTA}' {APC}>/dev/apc.xml&&"
                   "chmod 644 /dev/apc.xml&&chcon u:object_r:vendor_configs_file:s0 /dev/apc.xml&&"
                   f"mount -o bind /dev/apc.xml {APC}&&echo btaudio ok>/dev/kmsg\"\n"
                   "    setprop persist.bluetooth.a2dp_offload.disabled true\n")
    if log:
        end = "reboot recovery" if reboot else "wait"
        new_rc += ("    exec_background u:r:su:s0 root -- /system/bin/sh -c "
                   "\"logcat -b all -f /cache/l.txt -r8192 -n4&sleep 120;"
                   "logcat -b all -d>/cache/l.txt.boot;dmesg>/cache/k.txt;" + end + "\"\n")
    if vk:          # so age se o servico do vendor cair e entrar em reinicio
        new_rc += "on property:init.svc.vaultkeeper=restarting\n    stop vaultkeeper\n"
    old = dbg(img, "cat " + RC)
    if not old or b"u:r:su:s0" in old or b"init.svc.vaultkeeper" in old:
        die("init.rc ausente ou ja com patch; use a imagem original")
    keep, cont = [], False
    for line in old.split(b"\n"):
        s = line.strip()
        if not cont and (not s or s.startswith(b"#")):
            continue
        keep.append(line)
        cont = line.endswith(b"\\")
    body = b"\n".join(keep) + b"\n" + new_rc.encode()
    free = len(old) - len(body)
    if free < 0:
        die("sem espaco no init.rc")
    pad = b""
    while free:
        k = min(free, 80)
        pad += b"#" * (k - 1) + b"\n"
        free -= k
    rewrite(img, RC, old, body + pad)
    mode = "com log e reboot em 120 s" if reboot else "com log, sem reboot" if log else "sem log"
    print("[init.rc] atualizado:", mode)

if __name__ == "__main__":
    reboot = "--log-reboot" in sys.argv
    log = reboot or "--log" in sys.argv
    vk = "--manter-vaultkeeper" not in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--log") and a not in ("--manter-vaultkeeper", "--bt-audio")]
    if len(args) != 2:
        sys.exit(__doc__)
    if args[0] == "--checar":
        check_macperm(args[1])
    else:
        n, _ = check_macperm(args[1])
        fix_init(args[0], n > 0, log, reboot, vk, "--bt-audio" in sys.argv)
