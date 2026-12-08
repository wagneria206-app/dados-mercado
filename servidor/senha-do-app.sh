#!/usr/bin/env bash
# Define uma NOVA senha de acesso ao site (a que o app pede ao abrir). A senha antiga não é recuperável:
# o site guarda só um código embaralhado (hash). Rode:  sudo bash /srv/wf/codigo/servidor/instalar.sh --senha
# Gera o código no formato que o app confere (v1:iterações:sal:hash, PBKDF2-SHA256), grava em /etc/wf/app.env
# e republica para a nova senha valer. A senha em si nunca é guardada nem mostrada.
set -euo pipefail
ETC=/etc/wf; IT=310000
[ "$(id -u)" = 0 ] || { echo "rode com sudo"; exit 1; }
echo "Nova senha de acesso ao site (não aparece na tela enquanto você digita)."
read -r -s -p "Nova senha (mín. 8 caracteres): " s1; echo
read -r -s -p "Digite de novo: " s2; echo
[ "$s1" = "$s2" ] || { echo "as duas senhas não são iguais; tente de novo"; exit 1; }
[ "${#s1}" -ge 8 ] || { echo "muito curta: use ao menos 8 caracteres"; exit 1; }
cod=$(IT="$IT" S="$s1" python3 - <<'PY'
import os,hashlib,base64,unicodedata
it=int(os.environ["IT"]); pw=unicodedata.normalize("NFC",os.environ["S"]).encode()
sal=os.urandom(16)
K=hashlib.pbkdf2_hmac("sha256",pw,sal,it,dklen=32)      # mesma conta do app: deriveBits 256
h=hashlib.sha256(K).digest()                            # o app guarda SHA-256(K)
print("v1:%d:%s:%s"%(it,base64.b64encode(sal).decode(),base64.b64encode(h).decode()))
PY
)
unset s1 s2
case "$cod" in v1:*) : ;; *) echo "falha ao gerar o código"; exit 1 ;; esac
mkdir -p $ETC; umask 077
# mantém as outras linhas de app.env, troca só WF_SENHA
if [ -f $ETC/app.env ]; then grep -v '^WF_SENHA=' $ETC/app.env > $ETC/app.env.novo || true; else :> $ETC/app.env.novo; fi
printf 'WF_SENHA=%s\n' "$cod" >> $ETC/app.env.novo; mv $ETC/app.env.novo $ETC/app.env; chmod 600 $ETC/app.env; umask 022
echo "✔ nova senha gravada."
echo "Publicando o site com a nova senha…"
systemctl start wf-publicar && echo "✔ publicado. A nova senha já vale (abra o site numa janela anônima para testar)." \
  || echo "! a gravação deu certo, mas a publicação falhou; rode:  sudo systemctl start wf-publicar"
