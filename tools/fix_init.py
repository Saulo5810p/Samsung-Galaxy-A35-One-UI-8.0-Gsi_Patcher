#!/usr/bin/env python3
"""Grava no init.rc o filtro do vendor_mac_permissions e, se pedido, a captura de log.
Uso: python fix_init.py imagem.img vendor_mac_permissions.xml [--log | --log-reboot] [--manter-vaultkeeper] [--bt-audio] [--desativar=PACOTE] [--diag] [--pular-setup]
     python fix_init.py --checar vendor_mac_permissions.xml     (so valida o XML)
"""
import re, sys
from common import RC, SEL, VMP, dbg, die, rewrite

SED = (r"s#<signer signature=.[0-9a-fA-F]*.><allow-all/><package [^>]*>"
       r"<seinfo [^>]*/></package></signer>##g")

APC = "/vendor/etc/audio_policy_configuration_sec.xml"   # o que o One UI le
# Declara o A2DP no modulo "primary": o HAL principal da Samsung ja trata A2DP.
# O init nao aceita aspas dentro de "...": o XML usa ~ e o tr troca por aspa simples.
def _a2dp():
    ports = routes = ""
    for name, kind in (("Out", ""), ("Headphones", "_HEADPHONES"), ("Speaker", "_SPEAKER")):
        ports += (f"<devicePort tagName=~BT A2DP {name}~ type=~AUDIO_DEVICE_OUT_BLUETOOTH_A2DP{kind}~ "
                  "role=~sink~ encodedFormats=~AUDIO_FORMAT_SBC AUDIO_FORMAT_AAC~>"
                  "<profile name=~~ format=~AUDIO_FORMAT_PCM_16_BIT~ samplingRates=~44100 48000~ "
                  "channelMasks=~AUDIO_CHANNEL_OUT_STEREO~/></devicePort>")
        routes += f"<route type=~mix~ sink=~BT A2DP {name}~ sources=~primary-out,fast~/>"
    r = "/name=.primary./,/<\\/module>/s#</{0}>#{1}</{0}>#"
    # o _base.xml do vendor tambem inclui o modulo "bluetooth"
    inc = "s#</modules>#<xi:include href=~bluetooth_audio_policy_configuration.xml~/></modules>#"
    return f"-e '{r.format('devicePorts', ports)}' -e '{r.format('routes', routes)}' -e '{inc}'"
BTA = _a2dp()

# diagnostico de audio; o nome l.txt.diag faz o coletar2.sh copiar o arquivo
DIAG = ("(dumpsys media.audio_policy;echo ==MOUNTS;grep apc /proc/mounts;"
        "echo ==ARQUIVOS;find /odm /vendor/etc /system/etc -iname '*audio_policy*' -exec ls -lZ {} +;"
        f"echo ==LIDO;cat {APC}"
        ")>/cache/l.txt.diag 2>&1")

# pareamento: acumula entre reinicios; so conta as chaves, nunca as grava
PAR = ("while true;do (echo ==;date;getprop persist.bluetooth.a2dp_offload.disabled;"
       "ls -lZ /data/misc/bluedroid;grep -c LinkKey /data/misc/bluedroid/bt_config.conf"
       ")>>/cache/l.txt.par 2>&1;sleep 15;done")

def check_macperm(xml):
    data = open(xml, "rb").read()
    fixed, n = re.subn(SED[2:-3].encode(), b"", data)
    for s in re.findall(rb"<signer .*?</signer>", fixed, re.S):
        rest = re.sub(rb"<package .*?</package>", b"", s, flags=re.S)
        if b"<seinfo" not in rest:     # o Android 17 ignora <package>
            die("ha stanza invalida que o filtro nao cobre; me envie o XML")
    print(f"[2] mac_permissions do vendor: {n} stanza(s) a remover no boot")
    return n, fixed

def fix_init(img, macfix, log, reboot, vk=True, bt=False, off=(), diag=False, setup=False):
    if not (macfix or log or vk or bt or off or diag or setup):
        return
    if (macfix or log or bt or off or diag or setup) and not re.search(rb"^\(type su\)", dbg(img, "cat " + SEL + "plat_sepolicy.cil"), re.M):
        die("a GSI nao tem o dominio su (build user?); este patch nao serve")
    new_rc = "on post-fs-data\n" if macfix or log or bt else ""
    if macfix:
        new_rc += (f"    exec u:r:su:s0 root -- /system/bin/sh -c \"sed '{SED}' {VMP}>/dev/mac.xml&&"
                   "chmod 644 /dev/mac.xml&&chcon u:object_r:vendor_configs_file:s0 /dev/mac.xml&&"
                   f"mount -o bind /dev/mac.xml {VMP}&&echo macfix ok>/dev/kmsg\"\n")
    if bt:
        new_rc += (f"    exec u:r:su:s0 root -- /system/bin/sh -c \"sed {BTA} {APC}|tr '~' \\'>/dev/apc.xml&&"
                   "chmod 644 /dev/apc.xml&&chcon u:object_r:vendor_configs_file:s0 /dev/apc.xml&&"
                   f"mount -o bind /dev/apc.xml {APC}&&echo btaudio ok>/dev/kmsg\"\n")
    if log:
        end = "reboot recovery" if reboot else "wait"
        new_rc += ("    exec_background u:r:su:s0 root -- /system/bin/sh -c "
                   "\"logcat -b all -f /cache/l.txt -r8192 -n4&sleep 120;"
                   "logcat -b all -d>/cache/l.txt.boot;dmesg>/cache/k.txt;" + end + "\"\n")
    if vk:          # so age se o servico do vendor cair e entrar em reinicio
        new_rc += "on property:init.svc.vaultkeeper=restarting\n    stop vaultkeeper\n"
    if bt:          # sem isto o A2DP fica mudo: o caminho por hardware falha neste vendor
        new_rc += "on boot\n    setprop persist.bluetooth.a2dp_offload.disabled true\n"
    if off:
        new_rc += "on property:sys.boot_completed=1\n"
    for pkg in off:
        if not re.fullmatch(r"[A-Za-z0-9_.]+", pkg):
            die("nome de pacote invalido: " + pkg)
        new_rc += (f"    exec_background u:r:su:s0 root -- /system/bin/sh -c \"pm disable {pkg}&&"
                   f"echo desativado {pkg}>/dev/kmsg\"\n")
    if setup:       # sem SetupWizard o sistema fica "nao provisionado"; grava so uma vez
        new_rc += ("on property:sys.boot_completed=1\n"
                   "    exec_background u:r:su:s0 root -- /system/bin/sh -c \""
                   "settings get secure user_setup_complete|grep -qx 1||{ "
                   "settings put global device_provisioned 1&&"
                   "settings put global setup_wizard_has_run 1&&"
                   "settings put secure user_setup_complete 1&&"
                   "echo setup concluido>/dev/kmsg;}\"\n")
    if diag:
        new_rc += ("on property:sys.boot_completed=1\n"
                   f"    exec_background u:r:su:s0 root -- /system/bin/sh -c \"{DIAG}\"\n"
                   f"    exec_background u:r:su:s0 root -- /system/bin/sh -c \"{PAR}\"\n")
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
    args = [a for a in sys.argv[1:] if not a.startswith(("--log", "--desativar=")) and a not in ("--manter-vaultkeeper", "--bt-audio", "--diag", "--pular-setup")]
    if len(args) != 2:
        sys.exit(__doc__)
    if args[0] == "--checar":
        check_macperm(args[1])
    else:
        n, _ = check_macperm(args[1])
        fix_init(args[0], n > 0, log, reboot, vk, "--bt-audio" in sys.argv,
             [a.split("=", 1)[1] for a in sys.argv if a.startswith("--desativar=")],
             "--diag" in sys.argv, "--pular-setup" in sys.argv)
