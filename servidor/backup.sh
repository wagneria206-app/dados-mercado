#!/usr/bin/env bash
# Cópia de segurança diária dos dados e do código do servidor, criptografada com o restic.
# Dois destinos possíveis, escolhidos automaticamente:
#   - NUVEM (Cloudflare R2), quando existe /etc/wf/r2.env — recomendado: cópia fora de casa, sem hardware;
#   - DISCO USB local (etiqueta WFBACKUP), caso contrário.
# Guarda: 14 cópias diárias, 8 semanais e 12 mensais. A senha está em /etc/wf/restic.senha (anote-a em papel,
# FORA do servidor: sem ela, ninguém, nem você, abre a cópia).
set -euo pipefail
WF=${WF:-/srv/wf}
export RESTIC_PASSWORD_FILE=/etc/wf/restic.senha

if [ -f /etc/wf/r2.env ]; then
  # Destino: nuvem (Cloudflare R2, compatível com S3). O /etc/wf/r2.env (só o administrador lê) define:
  #   RESTIC_REPOSITORY=s3:https://<conta>.r2.cloudflarestorage.com/<bucket>
  #   AWS_ACCESS_KEY_ID=...   AWS_SECRET_ACCESS_KEY=...   (token do R2 com acesso só a esse bucket)
  set -a; . /etc/wf/r2.env; set +a
  : "${RESTIC_REPOSITORY:?falta RESTIC_REPOSITORY em /etc/wf/r2.env}"
  export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-auto}"   # o R2 usa a região "auto"
  restic cat config >/dev/null 2>&1 || restic init          # cria o repositório na primeira vez
else
  # Destino: disco USB local (etiqueta WFBACKUP). Se não estiver ligado, a cópia do dia fica de fora.
  DISCO=/dev/disk/by-label/WFBACKUP
  PONTO=/mnt/wf-backup
  export RESTIC_REPOSITORY=$PONTO/restic
  if [ ! -e "$DISCO" ]; then echo "sem destino: nuvem (R2) não configurada e disco WFBACKUP não está ligado: cópia de hoje não feita"; exit 0; fi
  mkdir -p "$PONTO"
  mountpoint -q "$PONTO" || mount -o nodev,nosuid,noexec "$DISCO" "$PONTO"
  trap 'sync; umount "$PONTO" 2>/dev/null || true' EXIT
  [ -d "$RESTIC_REPOSITORY" ] || restic init
fi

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
