#!/usr/bin/env bash
# Print kube/csoai-lab.yaml adapted for OpenShift: images from the namespace's internal registry
# (built by kube/openshift-builds.yaml), no hostPort/hostIP. ClusterIP only, no Route.
# LAB_STORAGE=hostpath uses a node directory instead of a PVC (the sandbox namespace is at its PVC quota).
# Usage: bash kube/render-openshift.sh <namespace> | oc apply -n <namespace> -f -
set -euo pipefail
NS="$1"
cd "$(dirname "$0")"
sed -e "s#localhost/csoai-lab-\(model\|python\):local#image-registry.openshift-image-registry.svc:5000/$NS/csoai-lab-\1:latest#" \
    -e 's#imagePullPolicy: IfNotPresent#imagePullPolicy: Always#' \
    -e 's#, hostPort: [0-9]*, hostIP: 127.0.0.1##' \
    csoai-lab.yaml \
  | if [ "${LAB_STORAGE:-pvc}" = hostpath ]; then
      sed -e "s|persistentVolumeClaim: { claimName: csoai-lab }  # LAB_STORAGE|hostPath: { path: ${LAB_HOSTPATH:-/tmp/csoai-lab-data}, type: DirectoryOrCreate }|"
    else cat; fi
