import sys
from dgen import *

W, H = 1280, 640
LANES = ["DEVELOPER", "GITHUB", "JENKINS · MGMT", "ARGO CD · MGMT", "APPS-PROD"]
TOP, LH = 48, 88
b = ""

# Lane dividers + label column
for i in range(len(LANES) + 1):
    y = TOP + i * LH
    strong = i in (0, len(LANES))
    b += f'\n  <line x1="24" y1="{y}" x2="{W-24}" y2="{y}" stroke="rgba(45,49,66,{0.22 if strong else 0.10})" stroke-width="1"/>'
b += f'\n  <line x1="168" y1="{TOP}" x2="168" y2="{TOP + LH*len(LANES)}" stroke="rgba(45,49,66,0.22)" stroke-width="1"/>'
for i, name in enumerate(LANES):
    b += f'\n  <text x="32" y="{TOP + i*LH + 48}" fill="{MUTED}" font-size="9" font-family="{MONO}" letter-spacing="0.18em">{name}</text>'

# Step geometry: lane i node y = TOP + i*LH + 20, h=48 ; columns w=144
def ny(lane): return TOP + lane * LH + 16
C = [184, 360, 536, 712, 888, 1064]
NW, NH = 144, 56

# ---- Arrows ----
# Dev push -> app repo (vertical, col0 center 256)
b += path(f"M 256,{ny(0)+NH} V {ny(1)}")
# app repo -> Build & test (right edge, then down into Build top at x=432)
b += path(f"M 328,{ny(1)+28} H 424 Q 432,{ny(1)+28} 432,{ny(1)+36} V {ny(2)}")
# Build -> Image -> Promote (within Jenkins lane)
b += path(f"M 504,{ny(2)+28} H 536")
b += path(f"M 680,{ny(2)+28} H 712")
# Promote -> taptech-gitops commit (right, up into gitops bottom at x=936)
b += path(f"M 856,{ny(2)+28} H 928 Q 936,{ny(2)+28} 936,{ny(2)+20} V {ny(1)+NH}")
# gitops commit -> OutOfSync (down from gitops bottom at x=984)
b += path(f"M 984,{ny(1)+NH} V {ny(3)}")
# OutOfSync -> Manual sync (within Argo lane)
b += path(f"M 1032,{ny(3)+28} H 1064")
# Manual sync -> Rollout (accent: the only deploy path)
b += path(f"M 1136,{ny(3)+NH} V {ny(4)}", kind="accent")

# ---- Arrow labels ----
b += label(264, ny(0)+NH+10, 32, "PUSH")
b += label(340, ny(1)+8, 76, "POLL · 5 MIN")
b += label(864, ny(2)-28, 64, "TAG BUMP")
b += label(992, ny(3)-36, 72, "WATCH · 3 MIN")
b += label(1144, ny(3)+NH+10, 40, "APPLY", ACCENT)

# ---- Steps ----
b += node(C[0], ny(0), NW, NH, "input", "1", "Merge to main", "source repo")
b += node(C[0], ny(1), NW, NH, "external", "2", "App repo", "commit &lt;sha&gt;")
b += node(C[1], ny(2), NW, NH, "backend", "3", "Build &amp; test", "mvn verify · specs")
b += node(C[2], ny(2), NW, NH, "backend", "4", "Image", "push :&lt;sha&gt; to registry")
b += node(C[3], ny(2), NW, NH, "backend", "5", "Promote", "kustomize set image")
b += node(C[4], ny(1), NW, NH, "external", "6", "taptech-gitops", "overlays/prod newTag")
b += node(C[4], ny(3), NW, NH, "backend", "7", "OutOfSync", "diff vs cluster")
b += node(C[5], ny(3), NW, NH, "focal", "8", "Manual sync", "UI · argocd · agent")
b += node(C[5], ny(4), NW, NH, "backend", "9", "Rollout → Ready", "pull image · secrets")

# ---- Callouts ----
cy = TOP + LH * len(LANES) + 28
b += f'''
  <text x="184" y="{cy}" fill="{MUTED}" font-size="14" font-style="italic" font-family="{SERIF}">jaiclaw-io promotes only when run with DEPLOY_VIA_GITOPS=yes; a plain commit stops after step 4.</text>
  <text x="184" y="{cy+20}" fill="{MUTED}" font-size="14" font-style="italic" font-family="{SERIF}">Rollback is git revert of the step-6 commit, then sync again.</text>'''

b += legend(H - 64, W, [
    (100, "input", "Person"),
    (180, "external", "Git repo"),
    (268, "backend", "Automated step"),
    (384, "focal", "Human gate"),
    (480, "arrow:default", "Handoff"),
    (580, "arrow:accent", "Deploy to prod"),
])

html = page("gitops-flow", "Swimlane · taptech-gitops",
            "From a commit to running in production",
            "From a commit to running in production",
            "A merged commit is polled by Jenkins, built and tested, pushed as an image tagged with its commit SHA, and promoted by a tag-bump commit to taptech-gitops; Argo CD then shows the app OutOfSync and a person syncs it, which rolls the new image out on apps-prod.",
            W, H, b)
open(sys.argv[1], "w").write(html)
