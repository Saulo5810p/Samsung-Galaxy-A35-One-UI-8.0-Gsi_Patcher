# Debloat opcional

Cria uma cópia da imagem sem as pastas dos apps listados:

    python bonus/debloat.py system.img debloated.img bonus/apps.txt

## Escolher os apps
`apps.txt` tem um caminho de `.apk` por linha. A lista incluída é de uma GSI **AOSP**.
Em outra imagem ext4, troque pelos nomes e caminhos correspondentes a ela. Para descobri-los:

    for d in app priv-app product/app product/priv-app system_ext/app system_ext/priv-app; do
      echo "== /system/$d"
      debugfs -R "ls -p /system/$d" system.img 2>/dev/null | cut -d/ -f6
    done
    debugfs -R "ls -p /system/product/app/Music" system.img

O primeiro comando lista as pastas; o último mostra o nome do `.apk` dentro de uma delas.
Só são aceitos APKs em `app/<Nome>/` ou `priv-app/<Nome>/`.

## Cuidados
- `Dialer` e `messaging` estão comentados: sem substitutos, você fica sem tela de chamada e sem SMS.
- Remover um componente essencial pode causar bootloop. Mantenha a imagem original.
- O tamanho não diminui: os blocos não são liberados, por segurança.
- O `e2fsck` acusará diferenças de blocos e contagens. Não rode reparo.
