import sys
from dgen import *

W, H = 1280, 720
b = ""
# Zones (drawn first)
b += zone(232, 216, 528, 176, "MGMT CLUSTER", 244, 72)
b += zone(232, 456, 1024, 128, "APPS-PROD CLUSTER · NAMESPACE TAPTECH-PROD", 244, 220)

# ---- Arrows (before nodes) ----
# 1 Developer -> GitHub
b += path("M 200,128 H 264")
# 2 GitHub -> Jenkins (SCM poll)
b += path("M 328,160 V 280")
# 3 Jenkins -> GitHub (tag-bump commit)
b += path("M 392,280 V 160")
# 4 GitHub -> Argo CD (Argo watches taptech-gitops)
b += path("M 584,160 V 280")
# 5 Jenkins -> Registry (push image), hops over the watch line at x=584
b += path("M 424,304 H 440 Q 448,304 448,296 V 256 Q 448,248 456,248 H 576 a 8,8 0 0,1 16,0 H 864 Q 872,248 872,256 V 280")
# 6 Registry -> workloads (image pull)
b += path("M 944,344 V 488")
# 7 Argo CD -> workloads (the only deploy path)
b += path("M 680,344 V 504 Q 680,512 688,512 H 816", kind="accent")
# 8 gitops-agent -> Argo CD API
b += path("M 424,520 H 592 Q 600,520 600,512 V 344", kind="link")
# 9 1Password -> External Secrets
b += path("M 1152,160 V 488")
# 10 Jenkins -X-> apps-prod (blocked: no cluster credentials)
b += path("M 304,344 V 440", dashed=True, marker=False)
b += f'\n  <line x1="292" y1="444" x2="316" y2="444" stroke="{ACCENT}" stroke-width="1.6"/>'

# ---- Arrow labels ----
b += label(208, 108, 48, "GIT PUSH")
b += label(272, 180, 48, "SCM POLL")
b += label(400, 180, 48, "TAG BUMP")
b += label(592, 180, 36, "WATCH")
b += label(616, 228, 60, "PUSH IMAGE")
b += label(952, 404, 60, "PULL IMAGE")
b += label(688, 404, 64, "MANUAL SYNC", ACCENT)
b += label(608, 404, 60, "API · TOKEN", LINK)
b += label(1088, 300, 56, "SECRETS")
b += label(228, 404, 68, "NO PROD CREDS", ACCENT)

# ---- Nodes ----
b += node(40, 96, 160, 64, "input", "USER", "Developer", "git push to main")
b += node(264, 96, 336, 64, "external", "GIT", "GitHub", "app repos · taptech-gitops")
b += node(1064, 96, 176, 64, "external", "VAULT", "1Password", "taptech-prod · taptech-mgmt")
b += node(264, 280, 160, 64, "backend", "CI", "Jenkins", "build · test · image")
b += node(560, 280, 160, 64, "focal", "CD", "Argo CD", "sole deployer · prod")
b += node(816, 280, 184, 64, "store", "OCI", "Registry", "tooling.taptech.net:5000")
b += node(264, 488, 160, 64, "backend", "AGENT", "gitops-agent", "Telegram · chat ops")
b += node(816, 488, 184, 64, "backend", "APPS", "Workloads", "holdings · jaiclaw · redis")
b += node(1064, 488, 176, 64, "backend", "ESO", "External Secrets", "1P items → Secrets")

# ---- Callout ----
b += f'''
  <text x="652" y="116" fill="{MUTED}" font-size="14" font-style="italic" font-family="{SERIF}">Jenkins never touches the cluster:</text>
  <text x="652" y="136" fill="{MUTED}" font-size="14" font-style="italic" font-family="{SERIF}">it commits a tag, Argo CD deploys it.</text>'''

b += legend(620, W, [
    (24 + 76, "focal", "Sole deployer"),
    (200, "backend", "Service"),
    (280, "store", "Image store"),
    (380, "external", "External / SaaS"),
    (500, "input", "Person"),
    (580, "arrow:default", "Data / control flow"),
    (720, "arrow:accent", "Deploy path"),
    (840, "arrow:link", "API call"),
    (944, "arrow:blocked", "Blocked (no credentials)"),
])

html = page("gitops-system", "Architecture · taptech-gitops",
            "How Argo CD, Jenkins and the clusters fit together",
            "Argo CD, Jenkins and Kubernetes for taptech-prod",
            "Jenkins builds images and commits tag bumps to the taptech-gitops repo; Argo CD on the mgmt cluster is the only component with credentials to deploy to the apps-prod cluster, which pulls images from the internal registry and secrets from 1Password through External Secrets.",
            W, H, b)
open(sys.argv[1], "w").write(html)
