#!/usr/bin/env bash
# Safely tears down DwellGuard Command Center cloud resources ONLY:
# the Cloud Run service and its dedicated runtime service account.
# The synthetic dataset lives in the repo, so there is no database to delete.
set -euo pipefail

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID in .env or environment}"
REGION="${REGION:-us-central1}"
CLOUD_RUN_SERVICE="${CLOUD_RUN_SERVICE:-dwellguard-command-center}"
CLOUD_RUN_SA_NAME="${CLOUD_RUN_SA_NAME:-dwellguard-cmd-sa}"
RUNTIME_SA="${CLOUD_RUN_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

echo "==> [1/2] Deleting Cloud Run service '${CLOUD_RUN_SERVICE}'..."
gcloud run services delete "${CLOUD_RUN_SERVICE}" \
  --project="${PROJECT_ID}" --region="${REGION}" --quiet || true

echo "==> [2/2] Deleting runtime service account '${RUNTIME_SA}'..."
gcloud iam service-accounts delete "${RUNTIME_SA}" --project="${PROJECT_ID}" --quiet || true

echo "==> DwellGuard cloud resources cleaned up cleanly!"
