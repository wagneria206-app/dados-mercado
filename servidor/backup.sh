#!/usr/bin/env bash
# Cópia de segurança diária dos dados e do código do servidor num disco USB (etiqueta WFBACKUP), criptografada com o restic.
# O disco pode ficar ligado no servidor; se não estiver, a cópia do dia fica de fora e o aviso vai para o registro.
# Guarda: 14 cópias diárias, 8 semanais e 12 mensais. A senha da cópia está em /etc/wf/restic.senha (anote-a também
# em papel: sem ela, ninguém, nem você, abre a cópia).
set -euo pipefail
WF=${WF:-/srv/wf}
DISCO=/dev/disk/by-label/WFBACKUP
PONTO=/mnt/wf-backup
export RESTIC_REPOSITORY=$PONTO/restic RESTIC_PASSWORD_FILE=/etc/wf/restic.senha
if [ ! -e "$DISCO" ]; then echo "disco de backup (WFBACKUP) não está ligado: cópia de hoje não feita"; exit 0; fi
mkdir -p "$PONTO"
mountpoint -q "$PONTO" || mount -o nodev,nosuid,noexec "$DISCO" "$PONTO"
trap 'sync; umount "$PONTO" 2>/dev/null || true' EXIT
[ -d "$RESTIC_REPOSITORY" ] || restic init
# Credenciais do servidor que entram na cópia (só as que existirem): app.env, a chave da Cloudflare
# (cloudflare.env) e o chaveiro que verifica a assinatura dos commits (gnupg = chave pública do GitHub).
# A senha do restic NÃO entra aqui de propósito (seria circular): anote-a em papel, fora do servidor.
segredos=()
for s in /etc/wf/app.env /etc/wf/cloudflare.env /etc/wf/gnupg; do [ -e "$s" ] && segredos+=("$s"); done
# dados.git: dados do mercado e o estado do robô do site.
# codigo:   o repositório git do app, com todo o histórico — restaura com "restic restore" e volta a rodar sem
#           depender do GitHub. O restic deduplica os pacotes do git: depois do 1º dia, a cópia do código é incremental.
restic backup --one-file-system --tag diario \
  --exclude='__pycache__' --exclude='*.pyc' \
  "$WF/dados.git" "$WF/logs" "$WF/publicar" "$WF/codigo" "${segredos[@]}"
restic forget --prune --keep-daily 14 --keep-weekly 8 --keep-monthly 12
restic check --read-data-subset=2%
echo "$(date '+%F %T') cópia feita: $(restic snapshots --latest 1 --compact | tail -2 | head -1)"
