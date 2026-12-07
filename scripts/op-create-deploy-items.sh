#!/usr/bin/env bash
# Creates the 1Password items the deployment checklist needs (vault taptech-prod).
# Every item here is read by an ExternalSecret through ClusterSecretStore "onepassword".
#
# Run as YOUR 1Password user (needs write access to vault taptech-prod). The
# service-account token in deployment/.env.crm-values only covers TapTech-Security, so
# it can't do this.
#   eval $(op signin)
#   ./scripts/op-create-deploy-items.sh check     # list what exists / what's missing
#   ./scripts/op-create-deploy-items.sh redis     # D3: three generated Redis passwords
#   ./scripts/op-create-deploy-items.sh agent     # B4-B6: gitops-agent items (prompts for values)
#   ./scripts/op-create-deploy-items.sh kubeconfig # B4: mints SA tokens on both clusters, stores kubeconfig
#   ./scripts/op-create-deploy-items.sh cloudflare # C1: external-dns token
#
# Item and field names MUST match remoteRef.key "<item>/<field>" in the manifests.
set -euo pipefail

VAULT=taptech-prod

# item|fields  (fields comma-separated; must match the ExternalSecrets)
ITEMS=(
  "TapTech-Anthropic-API|api-key"
  "TapTech-GitOps-Agent-Argocd|token"
  "TapTech-GitOps-Agent-Jenkins|username,token"
  "TapTech-GitOps-Agent-Git|token"
  "TapTech-GitOps-Agent-Bot|token,allowed-users"
  "TapTech-GitOps-Agent-Gateway|api-key"
  "TapTech-GitOps-Agent-Kubeconfig|kubeconfig"
  "cloudflare-dns|credential"
  "TapTech-CRM-Redis|password"
  "TapTech-MCP-Client-Redis|password"
  "TapTech-Calendar-Server-Redis|password"
)

exists() { op item get "$1" --vault "$VAULT" >/dev/null 2>&1; }

# Value from env var $1, else from file named by $1_FILE, else a hidden prompt on the terminal.
# (Works with macOS /bin/bash 3.2. With no terminal, e.g. Claude Code's `!`, set the env var.)
ask() {
  local var=$1 prompt=$2 val=${!1:-} file_var="${1}_FILE"
  if [[ -z "$val" && -n "${!file_var:-}" ]]; then val=$(<"${!file_var}"); fi
  if [[ -z "$val" ]]; then
    if [[ ! -t 0 ]]; then
      echo "error: no terminal to prompt for $var; set $var or $file_var" >&2
      exit 1
    fi
    read -r -s -p "$prompt: " val </dev/tty; echo >&2
  fi
  [[ -n "$val" ]] || { echo "error: $var is empty" >&2; exit 1; }
  printf '%s' "$val"
}

# Create the item, or edit its fields in place if it already exists.
# args: title, then field assignments like 'token[concealed]=xyz'
upsert() {
  local title=$1; shift
  if exists "$title"; then
    op item edit "$title" --vault "$VAULT" "$@" >/dev/null
    echo "updated  $title"
  else
    op item create --vault "$VAULT" --category "API Credential" --title "$title" "$@" >/dev/null
    echo "created  $title"
  fi
}

cmd_check() {
  for row in "${ITEMS[@]}"; do
    local item=${row%%|*} fields=${row#*|}
    if ! exists "$item"; then printf '%-34s MISSING\n' "$item"; continue; fi
    local missing=()
    IFS=, read -ra fs <<<"$fields"
    for f in "${fs[@]}"; do
      op read "op://$VAULT/$item/$f" >/dev/null 2>&1 || missing+=("$f")
    done
    if ((${#missing[@]})); then printf '%-34s exists, missing field(s): %s\n' "$item" "${missing[*]}"
    else printf '%-34s ok\n' "$item"; fi
  done
}

cmd_redis() {
  # Password category stores its value in the built-in field labelled "password".
  for t in TapTech-CRM-Redis TapTech-MCP-Client-Redis TapTech-Calendar-Server-Redis; do
    if exists "$t"; then echo "exists   $t (left alone)"; continue; fi
    op item create --vault "$VAULT" --category password --title "$t" \
      --generate-password='letters,digits,32' >/dev/null
    echo "created  $t"
  done
}

cmd_agent() {
  echo "Values come from env vars (or <VAR>_FILE) if set, otherwise hidden prompts."
  echo "  ARGOCD_TOKEN: argocd account generate-token --account taptech-gitops-agent --grpc-web --server argocd.taptech.net"
  echo "  JENKINS_TOKEN: Jenkins UI > (agent user) > Security > API Token > Add new token"
  echo "  GITOPS_REPO_TOKEN: GitHub fine-grained PAT, contents:write on glawson6/taptech-gitops"
  echo "  TELEGRAM_BOT_TOKEN: @BotFather; TELEGRAM_ALLOWED_USERS: comma-separated numeric user IDs"
  # Assign before use: a failing $(ask ...) inside an argument list would not trip set -e.
  local v1 v2
  if exists TapTech-Anthropic-API; then echo "exists   TapTech-Anthropic-API (left alone)"
  else v1=$(ask ANTHROPIC_API_KEY 'Anthropic API key'); upsert TapTech-Anthropic-API "api-key[concealed]=$v1"; fi
  v1=$(ask ARGOCD_TOKEN 'Argo CD token (account taptech-gitops-agent)')
  upsert TapTech-GitOps-Agent-Argocd "token[concealed]=$v1"
  v1=$(ask JENKINS_USER 'Jenkins username'); v2=$(ask JENKINS_TOKEN 'Jenkins API token')
  upsert TapTech-GitOps-Agent-Jenkins "username[text]=$v1" "token[concealed]=$v2"
  v1=$(ask GITOPS_REPO_TOKEN 'GitHub PAT for taptech-gitops')
  upsert TapTech-GitOps-Agent-Git "token[concealed]=$v1"
  v1=$(ask TELEGRAM_BOT_TOKEN 'Telegram bot token'); v2=$(ask TELEGRAM_ALLOWED_USERS 'Telegram allowed user IDs')
  upsert TapTech-GitOps-Agent-Bot "token[concealed]=$v1" "allowed-users[text]=$v2"
  if exists TapTech-GitOps-Agent-Gateway; then echo "exists   TapTech-GitOps-Agent-Gateway (left alone)"
  else v1=${JAICLAW_API_KEY:-$(openssl rand -hex 32)}; upsert TapTech-GitOps-Agent-Gateway "api-key[concealed]=$v1"; fi
}

# Mints a dedicated ServiceAccount + long-lived token on each cluster and stores one kubeconfig
# with two contexts: apps-prod (in-cluster address, since the pod runs there) and mgmt (public).
# Binding is cluster-admin because the agent runs helm upgrade / kubectl apply; tighten later
# if you want the agent read-mostly.
cmd_kubeconfig() {
  local tmp; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' RETURN
  mint() {  # ctx -> prints token; writes CA to $tmp/<ctx>.crt
    local ctx=$1
    kubectl --context "$ctx" apply -f - >/dev/null <<'YAML'
apiVersion: v1
kind: ServiceAccount
metadata: {name: taptech-gitops-agent, namespace: kube-system}
---
apiVersion: v1
kind: Secret
metadata:
  name: taptech-gitops-agent-token
  namespace: kube-system
  annotations: {kubernetes.io/service-account.name: taptech-gitops-agent}
type: kubernetes.io/service-account-token
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata: {name: taptech-gitops-agent}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: ClusterRole, name: cluster-admin}
subjects: [{kind: ServiceAccount, name: taptech-gitops-agent, namespace: kube-system}]
YAML
    local tok=""
    for _ in 1 2 3 4 5; do
      tok=$(kubectl --context "$ctx" -n kube-system get secret taptech-gitops-agent-token -o jsonpath='{.data.token}' 2>/dev/null || true)
      [[ -n "$tok" ]] && break; sleep 2
    done
    kubectl --context "$ctx" -n kube-system get secret taptech-gitops-agent-token -o jsonpath='{.data.ca\.crt}' | base64 -d > "$tmp/$ctx.crt"
    printf '%s' "$tok" | base64 -d
  }
  local prod_tok mgmt_tok
  prod_tok=$(mint taptech-prod)
  mgmt_tok=$(mint taptech-mgmt)
  local kc="$tmp/config"
  KUBECONFIG="$kc" kubectl config set-cluster apps-prod --server=https://kubernetes.default.svc \
    --certificate-authority="$tmp/taptech-prod.crt" --embed-certs=true >/dev/null
  KUBECONFIG="$kc" kubectl config set-cluster mgmt --server=https://104.225.223.215:16443 \
    --certificate-authority="$tmp/taptech-mgmt.crt" --embed-certs=true >/dev/null
  KUBECONFIG="$kc" kubectl config set-credentials apps-prod --token="$prod_tok" >/dev/null
  KUBECONFIG="$kc" kubectl config set-credentials mgmt --token="$mgmt_tok" >/dev/null
  KUBECONFIG="$kc" kubectl config set-context apps-prod --cluster=apps-prod --user=apps-prod >/dev/null
  KUBECONFIG="$kc" kubectl config set-context mgmt --cluster=mgmt --user=mgmt >/dev/null
  KUBECONFIG="$kc" kubectl config use-context apps-prod >/dev/null
  # Sanity: the mgmt context must work from here (apps-prod uses the in-cluster address).
  KUBECONFIG="$kc" kubectl --context mgmt get ns kube-system >/dev/null && echo "mgmt context ok"
  upsert TapTech-GitOps-Agent-Kubeconfig "kubeconfig[concealed]=$(cat "$kc")"
}

cmd_cloudflare() {
  echo "Cloudflare > My Profile > API Tokens > Create: Zone.DNS:Edit + Zone.Zone:Read, zone taptech.net"
  local tok
  tok=$(ask CF_API_TOKEN 'Cloudflare API token')
  upsert cloudflare-dns "credential[concealed]=$tok"
}

case "${1:-check}" in
  check) cmd_check ;;
  redis) cmd_redis ;;
  agent) cmd_agent ;;
  kubeconfig) cmd_kubeconfig ;;
  cloudflare) cmd_cloudflare ;;
  all) cmd_redis; cmd_agent; cmd_kubeconfig; cmd_cloudflare; cmd_check ;;
  *) echo "usage: $0 {check|redis|agent|kubeconfig|cloudflare|all}" >&2; exit 2 ;;
esac
