#!/usr/bin/env bash
# Resolve the full, pinned Jenkins plugin set for platform/jenkins/values.yaml.
#
# Runs jenkins-plugin-cli from the official controller image for the target
# LTS, so dependency resolution matches what the chart's init container does.
# Prints `name:version` lines for controller.installPlugins (top-level
# plugins plus every transitive dependency, latest compatible versions), and
# fails if any resolved version still has a published security warning.
#
#   ./scripts/jenkins-plugins-lock.sh 2.580.3 > /tmp/lock.txt
#
# Bump procedure: run with the chart's appVersion, paste the output over the
# generated block in platform/jenkins/values.yaml, commit, let mgmt-jenkins
# sync. Requires docker.
set -euo pipefail

JENKINS_VERSION=${1:?usage: $0 <jenkins-lts-version>   e.g. 2.580.3}

# Top-level plugins we actually want. Everything else is a dependency.
PLUGINS=(
  kubernetes
  workflow-aggregator
  git
  configuration-as-code
  credentials-binding
  job-dsl
  aws-credentials
  pipeline-aws
  kubernetes-credentials-provider
)

out=$(docker run --rm "jenkins/jenkins:${JENKINS_VERSION}-jdk21" \
  jenkins-plugin-cli --no-download --list --latest true --view-security-warnings \
  --plugins "${PLUGINS[@]}" 2>&1)

# --view-security-warnings prints a "Security warnings" section only when one applies.
if grep -qi 'security warning' <<<"$out"; then
  echo "$out" | sed -n '/[Ss]ecurity warning/,$p' >&2
  echo "error: resolved plugin set has security warnings" >&2
  exit 1
fi

awk '/^Resulting plugin list:/{p=1;next} p && NF==2 {print $1 ":" $2}' <<<"$out" | sort
