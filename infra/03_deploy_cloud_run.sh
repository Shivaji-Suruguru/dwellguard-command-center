#!/usr/bin/env bash
# Deploys the DwellGuard Command Center (MCP Toolbox loopback + Google ADK
# multi-agent app + local SQLite data layer) to Google Cloud Run with a
# dedicated least-privilege runtime service account (--condition=None).
set -euo pipefail

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID in .env or environment}"
REGION="${REGION:-us-central1}"
GEMINI_MODEL="${GEMINI_MODEL:-gemini-3.8-flash}"
GOOGLE_CLOUD_LOCATION="${GOOGLE_CLOUD_LOCATION:-global}"
CLOUD_RUN_SERVICE="${CLOUD_RUN_SERVICE:-dwellguard-command-center}"
CLOUD_RUN_SA_NAME="${CLOUD_RUN_SA_NAME:-dwellguard-cmd-sa}"

RUNTIME_SA="${CLOUD_RUN_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

echo "==> [1/3] Creating least-privilege Cloud Run runtime service account '${RUNTIME_SA}'..."
if gcloud iam service-accounts describe "${RUNTIME_SA}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "    Service account already exists; continuing."
else
  gcloud iam service-accounts create "${CLOUD_RUN_SA_NAME}" \
    --project="${PROJECT_ID}" \
    --display-name="DwellGuard Command Center Runtime SA"
fi

for ROLE in "roles/aiplatform.user" "roles/serviceusage.serviceUsageConsumer" "roles/logging.logWriter"; do
  echo "    Runtime SA -> ${ROLE}"
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${RUNTIME_SA}" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
done

echo "==> [2/3] Building & deploying '${CLOUD_RUN_SERVICE}' to Cloud Run (${REGION}) from source..."
ENV_VARS="PROJECT_ID=${PROJECT_ID}"
ENV_VARS+=",GOOGLE_GENAI_USE_VERTEXAI=TRUE"
ENV_VARS+=",GOOGLE_CLOUD_PROJECT=${PROJECT_ID}"
ENV_VARS+=",GOOGLE_CLOUD_LOCATION=${GOOGLE_CLOUD_LOCATION}"
ENV_VARS+=",GEMINI_MODEL=${GEMINI_MODEL}"
ENV_VARS+=",TOOLBOX_URL=http://127.0.0.1:5000"
ENV_VARS+=",DWELLGUARD_DATA_DIR=/app/data"

# Demo importer data is fully synthetic, so the UI is public for easy review.
# For private internal deployments swap --allow-unauthenticated for
# --no-allow-unauthenticated and grant roles/run.invoker explicitly.
gcloud run deploy "${CLOUD_RUN_SERVICE}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --source="." \
  --service-account="${RUNTIME_SA}" \
  --allow-unauthenticated \
  --memory="1Gi" \
  --cpu="1" \
  --timeout="300" \
  --min-instances="0" \
  --max-instances="2" \
  --set-env-vars="${ENV_VARS}"

echo "==> [3/3] Deployment complete!"
SERVICE_URL="$(gcloud run services describe "${CLOUD_RUN_SERVICE}" \
  --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")"
echo ""
echo "    Live Command Center URL: ${SERVICE_URL}"
