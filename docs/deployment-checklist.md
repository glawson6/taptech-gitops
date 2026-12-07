# Deployment checklist

Where everything stands on getting **taptech-gitops green** and
**taptech-gitops-agent running**, plus the CRM and Redis work around it.
Started 2026-12-07. Update the Status column as items land; when a row hits ✅
and stays there, it can go.

**End state (definition of done)**

1. Every Argo CD Application on mgmt and apps-prod is Synced/Healthy.
2. `taptech-gitops-agent-service-prod` is built by Jenkins, tag-bumped in this
   repo, synced, Ready, and answering on Telegram with working argocd,
   jenkins, git, kubectl and helm tools.

Legend: ✅ done · 🟡 in progress / waiting · ❌ broken · 👤 needs a human · ⏸ deferred

## A. gitops-agent code (`glawson6/taptech-gitops-agent`)

| # | Item | Status |
|---|---|---|
| A1 | Spring Boot 4.1.3 + JaiClaw 1.4.0 (Maven Central) + Spring AI 2.0.1; private repos dropped | ✅ `4c42df8` |
| A2 | Spring AI 2.0 property rename (`chat.options.*` → `chat.*`); Telegram polling `native` | ✅ |
| A3 | Builds from Central alone: Jenkins #8 resolved everything into an empty repo, 47 specs green | ✅ |
| A3b | Exclude `jaiclaw-channel-line` (OkHttp 5 vs 4 clash broke every chat with `NoSuchMethodError`) | ✅ |
| A4 | Image: jenkins-cli.jar, helm-diff under `HOME=/home/nonroot`, verified read-only + uid 1000 | ✅ |
| A5 | Jenkinsfile: no `timestamps()` / `junit` (plugins not installed) | ✅ `54f9f49` |
| A6 | Local run: starts in 3s; MiniMax chat + argocd, jenkins, kubectl tools return live data | ✅ |

## B. gitops-agent deploy (`applications/taptech-gitops-agent-service`)

| # | Item | Status |
|---|---|---|
| B1 | ExternalSecret `taptech-gitops-agent-kubeconfig` ← `TapTech-GitOps-Agent-Kubeconfig/kubeconfig` | ✅ |
| B2 | Deployment: kubeconfig mounted at `/etc/gitops-agent/config`; writable `~/.cache`, `~/.config`, `~/.kube`; probes on `/api/health` (JaiClaw denies `/actuator/health` without a key) | ✅ |
| B3 | ConfigMap: MiniMax (`ANTHROPIC_BASE_URL`, `MiniMax-M2.7`), `KUBECONFIG`, `KUBECTL_CONTEXT=apps-prod` | ✅ |
| B4 | 1Password items in `taptech-prod` (Anthropic/MiniMax key, Argo CD, Jenkins, Git, Bot, Gateway, Kubeconfig) | ✅ all present and verified |
| B5 | Argo CD token for account `taptech-gitops-agent` | ✅ verified (200) |
| B6 | Jenkins API token | ✅ verified (200) |
| B7 | Jenkins job `taptech-gitops-agent-service` green, tag-bump commit pushed | 🟡 |
| B8 | Manual sync `taptech-gitops-agent-service-prod` | 🟡 |
| B9 | Pod Ready; Telegram answers; kubectl on `apps-prod` and `mgmt` | 🟡 |

Kubeconfig: `scripts/op-create-deploy-items.sh kubeconfig` mints a
`kube-system/taptech-gitops-agent` ServiceAccount token (cluster-admin) on each
cluster and stores one kubeconfig with contexts `apps-prod` (in-cluster address)
and `mgmt` (public endpoint). Re-run it to rotate.

## C. Platform green

| # | Item | Status |
|---|---|---|
| C1 | external-dns: 1Password `cloudflare-dns/credential` (CF token, Zone.DNS:Edit + Zone:Read on taptech.net) | ❌ 👤 missing; `scripts/op-create-deploy-items.sh cloudflare` |
| C2 | ExternalSecret drift: `ignoreDifferences` moved from `configs.rbac` (silently ignored) to `configs.cm`, plus `target.deletionPolicy` | ✅ |
| C3 | sentinel CRD `priority: 0` drift: `ignoreDifferences` on the Application. Real fix: drop `priority: 0` from `taptech-sentinel/deployment/helm/crds/*.yaml` | ✅ workaround · ⏸ source fix |
| C4 | StatefulSet `volumeClaimTemplates` drift (keycloak-postgres, redis): global `ignoreDifferences` | ✅ |
| C5 | `.idea/`, `*.iml` ignored | ✅ |
| C6 | Inventory doc corrected (gitops-agent was marked ✅ but never synced) | ✅ |

## D. Redis on apps-prod

| # | Item | Status |
|---|---|---|
| D1 | `argocd/clusters/apps-prod/redis.yaml` (platform, wave 1, auto-sync, selfHeal off) | ✅ |
| D2 | `platform/redis/manifests/apps-prod`: Service `redis-master`, StatefulSet (7.4-alpine, AOF, 5Gi), ExternalSecret `redis-auth` templating one ACL line that accepts all three app passwords for `default` | ✅ tested locally |
| D3 | 1Password `TapTech-{CRM,MCP-Client,Calendar-Server}-Redis/password` | ✅ present |
| D4 | Live check: each password AUTHs, `SELECT 2` works | 🟡 after sync |

## E. CRM (`taptech-company`)

| # | Item | Status |
|---|---|---|
| E1 | JaiClaw 1.4.0, Boot 4.1.3, Spring AI 2.0.1; embabel repos dropped | ✅ |
| E2 | `StageDefinition.builder(...)` in `RedisPipelineDraftStoreSpec`; `.options` removed from agent-app yml; two stale specs from `a6f95b0` fixed (`LeadEmailSubscriberSpec`, `ProtectAutoConfigurationSpec`) | ✅ |
| E3 | `Jenkinsfile.deploy`: JKube jib build+push (linux-build profile, SHA tag), `-DskipITs` (no Docker on agents); kaniko and `strategy=none` gone | ✅ |
| E4 | Jenkins `taptech-crm-deploy` green | 🟡 |
| E5 | Manual sync `taptech-crm-prod` (needs D) | 🟡 |

## F. Deferred

| # | Item | Notes |
|---|---|---|
| F1 | mcp-client / mcp-calendar Jenkins | Same `jkube.build.strategy=none` failure; source lives in `taptech-ai-agent-parent`, job points at `taptech-chatbot-parent` |
| F2 | holdings-ui Jenkins | `npm: not found`; sibling `@taptech/aiagent-ui` file dependency |
| F3 | meshcentral | `applications/meshcentral/` exists locally, never committed |
| F4 | taptech-prod-temp VPS (172.93.54.236) | Unreachable; decide whether to decommission |
| F5 | Rotate the MiniMax API key | It was exposed in a chat transcript on 2026-12-07 |
