# Jenkins

Jenkins runs on the management cluster as a GitOps-managed component
(`platform/jenkins/`), and schedules build agents as pods in the
`jenkins-agents` namespace on that same cluster.

Because controller and agents share a cluster there is **no external
authentication to configure** — no API URL, no CA bundle, no service-account
token to paste into the UI. Jenkins uses its own pod identity. The Kubernetes
cloud is declared in JCasC in `platform/jenkins/values.yaml`, not clicked
together in the web interface.

## What Jenkins is allowed to do

`platform/jenkins-agents/rbac.yaml` grants exactly one thing outside its own
namespace: create and watch pods in `jenkins-agents`.

It has no access to Deployments, no access to the `taptech-*` namespaces, and no
credentials for the applications cluster at all. It deploys by committing to
git. Argo CD is the only component that talks to the applications cluster.

## Credentials

All three come from the `taptech-mgmt` 1Password vault via ExternalSecrets in
`platform/jenkins/manifests/mgmt/` — nothing lives in Jenkins' own credential
store, so rotation is a 1Password edit.

| Secret | Namespace | Used for |
|---|---|---|
| `jenkins-admin` | `jenkins` | initial admin login |
| `registry-push` | `jenkins-agents` | pushing images |
| `gitops-repo` | `jenkins-agents` | committing tag bumps here |

## Pipeline shape

The deploy stage is a git commit, not a kubectl call.

```groovy
pipeline {
  agent {
    kubernetes {
      yaml '''
        apiVersion: v1
        kind: Pod
        spec:
          containers:
            - name: maven
              image: maven:3.9-eclipse-temurin-21
              command: ["cat"]
              tty: true
            - name: kaniko
              image: gcr.io/kaniko-project/executor:debug
              command: ["cat"]
              tty: true
              volumeMounts:
                - name: registry
                  mountPath: /kaniko/.docker
            - name: tools
              image: alpine/k8s:1.31.0
              command: ["cat"]
              tty: true
          volumes:
            - name: registry
              secret:
                secretName: registry-push
                items:
                  - key: .dockerconfigjson
                    path: config.json
      '''
    }
  }

  environment {
    APP      = 'customer-service'
    REGISTRY = 'registry.taptech.net/taptech'
    TAG      = "${env.GIT_COMMIT.take(12)}"
  }

  stages {
    stage('Build & test') {
      steps { container('maven') { sh 'mvn -B clean verify' } }
    }

    stage('Image') {
      steps {
        container('kaniko') {
          sh '/kaniko/executor --context=. --destination=$REGISTRY/$APP:$TAG'
        }
      }
    }

    stage('Promote') {
      steps {
        container('tools') {
          withCredentials([usernamePassword(credentialsId: 'gitops-repo',
                                            usernameVariable: 'GIT_USER',
                                            passwordVariable: 'GIT_TOKEN')]) {
            sh '''
              git clone https://$GIT_USER:$GIT_TOKEN@github.com/taptech/taptech-gitops.git gitops
              cd gitops/applications/$APP/overlays/prod
              kustomize edit set image $REGISTRY/$APP=$REGISTRY/$APP:$TAG
              cd -
              cd gitops
              git config user.email jenkins@taptech.net
              git config user.name  jenkins
              git commit -am "deploy($APP): prod -> $TAG [skip ci]"
              git push
            '''
          }
        }
      }
    }
  }
}
```

The commit makes the Argo CD Application OutOfSync. A human presses Sync — prod
has no `automated` block, deliberately. If you would rather the review happen
before the commit lands, have the pipeline open a pull request instead; that is
the stronger gate, since it puts a one-line diff in front of a reviewer.

## Provisioning pipeline jobs (JobDSL seed)

Deploy pipelines are declared as JobDSL groovy files under
`platform/jenkins/jobs/`. One seed job (`seed-jobs`) reads them and
creates/updates the downstream Jenkins jobs. **The seed job itself is
provisioned via the Jenkins REST API — nothing is clicked in the UI.**

Bootstrap (one time per Jenkins install):

```
scripts/jenkins-bootstrap-seed.sh
# reads op://taptech-mgmt/jenkins-ai-agent/password
# POST /createItem?name=seed-jobs   →   HTTP 200 (or 400 already-exists → PUT config.xml)
# POST /job/seed-jobs/build         →   materializes downstream jobs
```

After that, every deploy pipeline change is a git commit:
- **New service?** Drop `platform/jenkins/jobs/<name>.groovy` and push. The
  seed job's next SCM poll (every 5 min) creates the pipeline.
- **Change a pipeline?** Edit its `.groovy`. Same 5-minute cycle.
- **Change the actual build steps?** Edit `Jenkinsfile.deploy` in the
  service's SOURCE repo. Its own SCM trigger picks it up.

See `scripts/jenkins-bootstrap-seed.sh` for the API calls and
`scripts/jenkins-seed.Jenkinsfile` for what the seed job runs.

## Upgrading Jenkins and plugins

Core and plugins move together, and plugins are **pinned**.

- Core: the chart's `appVersion` (`argocd/clusters/mgmt/jenkins.yaml`,
  `targetRevision`). The controller and default agent are held on JDK 21 in
  `platform/jenkins/values.yaml` (`controller.image.tagLabel`, `agent.image.tag`);
  the chart's default is jdk25.
- Plugins: `controller.installPlugins` in `platform/jenkins/values.yaml` is a
  generated lock of the top-level plugins plus every transitive dependency.
  `installLatestPlugins: false` and `overwritePlugins: true` make the pod's
  plugin dir exactly that list on every start.

Procedure:

1. Pick the newest chart whose appVersion is the LTS you want (give a fresh
   release a day): `curl -s https://charts.jenkins.io/index.yaml`.
2. `./scripts/jenkins-plugins-lock.sh <appVersion>` and paste its output over
   the generated block. It fails if any resolved plugin has a published
   security warning.
3. `helm template jenkins jenkins --repo https://charts.jenkins.io --version <v>
   -f platform/jenkins/values.yaml -f platform/jenkins/clusters/mgmt.yaml` and
   diff the JCasC ConfigMaps against the live ones.
4. Quiet down (`POST /quietDown`) and back up `JENKINS_HOME`:
   `kubectl -n jenkins exec jenkins-0 -c jenkins -- tar czf - -C /var/jenkins_home --exclude=./caches --exclude=./workspace . > jenkins-home-<ver>.tgz`
   (it contains `secrets/master.key` and `credentials.xml` -- keep it private).
5. Commit, push, let `mgmt-jenkins` sync.

**Known snag:** Argo CD applies the plugin ConfigMap and the StatefulSet a beat
apart, so the StatefulSet can create `jenkins-0` from an interim revision (old
image + new plugin lock). Its init container then fails ("requires a greater
version of Jenkins") and Kubernetes will not replace a failing pod on an old
revision by itself. Check `kubectl -n jenkins get pod jenkins-0 -o
jsonpath='{.metadata.labels.controller-revision-hash}'` against the
StatefulSet's `status.updateRevision`; if they differ, delete the pod. The PVC
is kept. Hit on 2026-12-08 going 2.568.2 -> 2.580.3.

Rollback: `git revert` the upgrade commit. If the older core will not start on
config written by the newer one, restore the tarball into the PVC.

## Why not Argo CD Image Updater

It watches the registry and writes tags back itself, removing the commit step.
It also means a new image can reach a cluster without anyone deciding it should.
With Jenkins committing, the build that produced the artifact and the commit
that deploys it are one traceable event. Revisit if the commit step becomes
tedious across many services.

## A note on co-location

Jenkins executes code it did not write — `mvn verify` resolves transitive
dependencies and runs their plugins. On the management cluster it shares a pod
network with Argo CD, and Kubernetes namespaces are not a network boundary by
default.

RBAC covers the serious outcomes and is already scoped tightly. NetworkPolicies
would close off reconnaissance and outbound exfiltration; they are deliberately
not in this repo yet. Both MicroK8s (Calico) and K3s (kube-router) enforce them
when you want to add them.
