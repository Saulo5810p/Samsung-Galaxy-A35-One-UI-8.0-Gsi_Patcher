# Patcher de GSI ext4 para Galaxy A35

Corrige problemas que impedem ou atrapalham GSIs Android 17 (AOSP e ports One UI) no Galaxy A35.
Projeto não oficial. **Use por sua conta e risco.**

## Autoria e uso de IA
Não sou programador e tenho pouco conhecimento técnico. Este projeto, como outros repositórios meus,
foi construído com ajuda de inteligência artificial. Quero deixar isso explícito e, mesmo sem
entender tudo, ajudar quem tem o mesmo problema.

| Quem | Papel |
|---|---|
| [Saulo5810p](https://github.com/Saulo5810p) | ideia, decisões, testes no aparelho real, coleta de logs e publicação |
| Claude (IA da Anthropic), coautor | análise dos logs, diagnóstico, código, testes em imagens simuladas e documentação |

**O que isso significa para você**
- O código foi escrito por IA e não passou por revisão de um desenvolvedor Android. Leia antes de usar.
- Claude não mantém o repositório nem responde issues. Posso não conseguir explicar detalhes técnicos.
- Relatos com logs e correções de quem entende do assunto são bem-vindos.
- Projeto sem vínculo ou endosso da Anthropic ou da Samsung.

## Resultado comprovado
| Item | Valor |
|---|---|
| Aparelho | Galaxy A35 5G, SM-A356E |
| Firmware | A356EXXU5CYI8, Android 16, One UI 8 |
| GSI | [treble_aosp 17.0.0-202612241758](https://github.com/cawilliamson/treble_aosp/releases/tag/17.0.0-202612241758), via DSU |
| Requisitos usados | bootloader desbloqueado, root, TWRP |

Confirmado: boot completo, Bluetooth ligando e debloat opcional.
**Não verificado sistematicamente:** chamadas, dados móveis, Wi-Fi, câmera, áudio e biometria.

A correção foi validada no aparelho como script único. A versão modular deste repositório
gerou imagem idêntica a ele numa simulação.

## O mesmo padrão em 3 GSIs
Segundo os testes do autor, o padrão de falhas se repetiu em **RestlessOS**, **AOSP Treble** e
num **port XGSI do One UI 9.5**. Em outra GSI que não dá boot no A35, comece por aqui.

## XGSI One UI 9.5 (Android 17 QPR2, base S26 Ultra)
Testada em 26/12/2026 via DSU: boot completo e funções testadas pelo autor funcionando,
**exceto o áudio por Bluetooth**.

| Sintoma ou descoberta | Solução |
|---|---|
| `init` reinicia aos 4 s (`conflicting genfscon rules`), 3 ocorrências | `fix_genfscon.py` |
| Build `user`: o tipo `su` existe, mas sem `typepermissive` | `fix_su.py` |
| XML do vendor já filtrado quando o patch roda numa GSI corrigida | `patch.py` desmonta antes de ler |
| Certificado Bluetooth já está no signer `platform` | `fix_btcert.py` avisa e segue |
| `vaultkeeperd` reinicia em loop (visto também na AOSP) | parado só se cair |

**Áudio por Bluetooth (`--bt-audio`):** confirmado no aparelho com a descarga A2DP desativada, que a
opção agora desativa no boot (essa automação ainda não foi testada). O One UI lê
`audio_policy_configuration_sec.xml`; a opção declara o A2DP nele e inclui o módulo `bluetooth` do vendor.

**Efeitos e Dolby (`--efeitos`, experimental, não testado):** o `build.prop` do port os desliga.

**Digital (em aberto):** o cadastro inicia, mas o dedo não é detectado. O toque chega ao framework
(`FOD PRESS`), mas a tela não ilumina o dedo e o HAL fica esperando. Hipótese: o framework do S26 Ultra
está configurado para sensor ultrassônico, e o A35 tem sensor óptico. Exigiria alterar o framework.

**Segurança:** `fix_su.py` deixa o domínio `su` permissivo quando ele não é (builds `user`).
`--manter-vaultkeeper` mantém o serviço da Samsung como está.

**Log inundado:** na XGSI, `com.qualcomm.location` quebra em loop e apaga o restante do log em cerca
de 1 minuto. `--desativar=com.qualcomm.location` desativa o app depois do boot.

## GSI One UI 8.0 do Galaxy S23 FE
Testada em 28/12/2026 no SM-A356E (firmware A356EXXU5CYI8), via DSU. Muita coisa funciona;
não houve teste sistemático de todas as funções.

    python patch.py original.img saida.img --log --termico --desativar=com.android.nfc

### Térmico (`--termico`)
- **Sintoma:** aviso de erro no XML de política a cada boot. Num teste anterior, sem log, foram
  observados 77-80 °C.
- **Causa:** o `floating_feature.xml` pedia `siop_r11s_exynos2200` (S23 FE), com um valor de GPU
  (`500000`) recusado no A35. Pelo código do serviço, quando a leitura falha ele carrega uma
  política sem limite de CPU e GPU.
- **Correção:** apontar para `siop_a35x_s5e8835`, que já existe no APK desta GSI
  (`tools/fix_siop.py`).

| Teste com a correção | Temperatura da bateria |
|---|---|
| 22 min de navegador, vídeo e música | 39,9 °C (uma leitura no fim) |
| cerca de 10 min de jogo | 40,0 a 40,3 °C |

O log do primeiro boot mostrou o serviço limitando a GPU a 845 MHz a 40,6 °C de superfície.

**Limitações:** não foram testados jogo 3D pesado por 30 minutos ou mais nem uso carregando.
A temperatura da bateria não é a do chip. A política reduz CPU e GPU conforme esquenta, então o
desempenho pode cair. Não há garantia: acompanhe a temperatura com
`su -c 'cat /sys/class/power_supply/battery/temp'` (392 = 39,2 °C).

### NFC (desativado)
`com.android.nfc` quebrava em loop e fazia o aparelho vibrar. O `diag.txt` mostra só
`libnfc_sec_jni.so`; a `libnfc_nci_jni.so` que o app procura não está na GSI.
`--desativar=com.android.nfc` desativa o app depois do boot: houve quebras no primeiro minuto e
depois pararam. **O NFC não funciona, inclusive pagamento por aproximação.**

## Apps de sistema e WebView (opcional, não testado no aparelho)
Testado apenas em imagem simulada. Coloque os APKs (não incluídos no repositório) em:

    webview/webview.apk                        (org.ungoogled.chromium.webview)
    UngoogledChromium/UngoogledChromium.apk    (org.ungoogled.chromium.stable)

No Termux: `pkg install -y e2fsprogs aapt2 apksigner openjdk-21`. Rode nesta ordem:

    python patch.py original.img saida.img --log --termico --desativar=com.android.nfc
    python bonus/adicionar_system_apps.py saida.img
    python bonus/customwebview.py saida.img
    python bonus/debloat.py saida.img final.img bonus/apps.txt

- Os dois primeiros scripts de `bonus/` **alteram a própria `saida.img`**. Se falharem, gere-a de novo.
- O debloat vem por último, porque deixa o `e2fsck` acusando diferenças. Instale a `final.img`.
- Os destinos dos APKs ficam em `bonus/apps_sistema.txt`.
- O WebView é declarado por um overlay em `overlay/`; o `framework-res.apk` não é alterado.
- Confira no aparelho: `su -c 'cmd webviewupdate set-webview-implementation org.ungoogled.chromium.webview'`
  e `su -c 'dumpsys webviewupdate'`.

## Problemas encontrados e corrigidos
Base: SM-A356E, firmware A356EXXU5CYI8, Android 16 / One UI 8.
GSI: treble_aosp 17.0.0-202612241758 (ext4), via DSU. Data: 25/12/2026.

### 1. Tela preta / reinício logo após o kernel
- **Evidência** (`last_kmsg`): `secilc: Found conflicting genfscon rules`; o `init` faz `InitFatalReboot`.
- **Causa:** vendor e GSI rotulam os mesmos caminhos de formas diferentes.

| Caminho | Vendor | GSI |
|---|---|---|
| `sysfs /bus/usb/devices` | `sysfs_ss_writable` | `sysfs_usb` |
| `proc /sys/kernel/firmware_config` | `proc_fmw_config` | `proc_firmware_config` |

- **Correção:** comentar na GSI as 2 regras em conflito (`fix_genfscon.py`).

### 2. Animação de boot em loop
- **Evidência:** `system_server` caiu 21 vezes, com `Unable to load SELinux MMAC policy` e
  `Only seinfo tag XOR package tags are allowed within a signer stanza`.
- **Causa:** o Android 17 ignora `<package>`; a stanza de `com.att.iqi` do vendor fica vazia.
- **Correção:** no boot, a GSI monta por cima uma cópia filtrada do XML. A partição vendor não muda
  (`fix_init.py`).
- **Resultado:** `Boot is finished` e um único início do `system_server`.

### 3. Bluetooth não funcionava
- **Evidência:** `No match for app with uid 1002, seinfo default` e abortos de `com.android.bluetooth`.
- **Causa provável:** o certificado `bluetooth` do `plat_mac_permissions.xml` era diferente do
  certificado do APK no apex. O script confirmou a diferença.
- **Correção:** usar o certificado do próprio APK (`fix_btcert.py`).
- **Resultado:** estado `ON`, sem os erros acima.
- **Observação:** por estar em arquivos da GSI, a falha talvez não seja exclusiva da Samsung (não verificado).

### 4. Problema da própria ferramenta de debloat
As primeiras versões deixavam APKs visíveis na raiz em leitores de `.img` (MT Manager, ZArchiver).
A versão atual zera também os registros desses arquivos (`bonus/debloat.py`).

### Método de depuração
Sem acesso por `adb` durante a falha: logcat e dmesg gravados em `/cache` pelo `init.rc`,
reinício no TWRP e coleta com `recovery/coletar2.sh`.

## Outros aparelhos
Galaxy A54, M35 e M54 usam o mesmo SoC (Exynos 1380), mas **não foram testados**.
SoC igual não significa hardware nem vendor iguais. Outros SoCs também não foram testados.

## O que corrige
| Ferramenta | Problema |
|---|---|
| `tools/fix_genfscon.py` | regras `genfscon` da GSI em conflito com o vendor |
| `tools/fix_init.py` | `<package>` no `vendor_mac_permissions.xml`, que o Android 17 não aceita |
| `tools/fix_su.py` | domínio `su` sem permissões em builds `user` |
| `tools/fix_btcert.py` | Bluetooth abortando por certificado diferente no `plat_mac_permissions.xml` |
| `tools/fix_siop.py` | política térmica de outro aparelho em GSIs One UI (`--termico`) |

## Requisitos
- Imagem **ext4 crua** (não sparse, não EROFS), com o tipo `su` na política
- Termux: `pkg install -y python e2fsprogs` (e `erofs-utils`, se o apex for EROFS)
- Espaço livre para uma cópia da imagem

## Uso
Rode no sistema original ou numa GSI já instalada como sistema principal, **não dentro do DSU**:

    python patch.py original.img system.img --log

Na primeira vez, o root é usado para copiar dois arquivos do seu vendor para `vendor/`.
Após atualizar o firmware, apague essa pasta. Não a publique.

| Opção | Log em `/cache` | Reinicia em 120 s |
|---|---|---|
| (nenhuma) | não | não |
| `--log` | sim | não |
| `--log-reboot` | sim | sim |

Depois instale `system.img` via DSU. Para trocar uma GSI já instalada, rode antes
`su -c 'gsi_tool wipe'` (**apaga os dados da GSI**).

O `/cache` guarda cerca de 40 MB de log, o que pode durar poucos minutos. Reproduza a falha e
vá logo para o TWRP.

## Triagem (não altera a imagem)
    sh tools/triagem.sh original.img > triagem.txt

## Coletar logs
1. Copie `recovery/coletar2.sh` para o cartão SD.
2. Após a falha, abra o terminal do TWRP e rode `sh /external_sd/coletar2.sh`.
3. A pasta `log_gsi_*` é criada no cartão.

**Os logs podem conter identificadores do aparelho e dados pessoais.** Revise antes de compartilhar.

## Se o script parar
Ele apaga a saída incompleta. Abra uma issue com a mensagem e o nome da GSI.
Passar pelo script não garante boot: cada GSI pode ter erros próprios.

## Extra
Remoção opcional de apps: [bonus/DEBLOAT.md](bonus/DEBLOAT.md).

## Licença
[Apache 2.0](LICENSE).
