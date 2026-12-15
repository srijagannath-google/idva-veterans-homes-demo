#!/usr/bin/env bash
# Provision isolated GCP sandbox project for the Illinois Veterans' Homes 100% Synthetic Demo.
# Prerequisites:
#   1. Run `gcloud auth login <YOUR_GCLOUD_ACCOUNT>`
#   2. Run `gcloud auth application-default login`
#   3. Set BILLING_ACCOUNT_ID and (optionally) GCP_PROJECT_ID / GEMINI_API_KEY
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:-idva-veterans-homes-demo}"
REGION="${GCP_REGION:-us-central1}"
BUCKET_NAME="${GCS_FIXTURES_BUCKET:-${PROJECT_ID}-fixtures}"
BQ_DATASET="${BQ_DATASET:-idva_demo}"
SA_NAME="idva-demo-runtime"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
MA_TEMPLATE="idva-demo-guardrails"

echo "==> Target sandbox project: ${PROJECT_ID} (region: ${REGION})"

if ! gcloud projects describe "${PROJECT_ID}" >/dev/null 2>&1; then
  echo "==> Creating isolated sandbox project ${PROJECT_ID}..."
  CREATE_ARGS=("${PROJECT_ID}" "--name=IDVA Veterans Homes Demo")
  if [[ -n "${GCP_ORG_ID:-}" ]]; then
    CREATE_ARGS+=("--organization=${GCP_ORG_ID}")
  elif [[ -n "${GCP_FOLDER_ID:-}" ]]; then
    CREATE_ARGS+=("--folder=${GCP_FOLDER_ID}")
  fi
  gcloud projects create "${CREATE_ARGS[@]}"
fi

if [[ -n "${BILLING_ACCOUNT_ID:-}" ]]; then
  echo "==> Linking billing account ${BILLING_ACCOUNT_ID}..."
  gcloud billing projects link "${PROJECT_ID}" --billing-account="${BILLING_ACCOUNT_ID}"
else
  echo "WARNING: BILLING_ACCOUNT_ID not set; ensure billing is linked before enabling paid APIs."
fi

PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')"
echo "==> Project number: ${PROJECT_NUMBER}"

echo "==> Enabling required Google Cloud APIs (including discoveryengine & iamcredentials)..."
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  aiplatform.googleapis.com \
  discoveryengine.googleapis.com \
  documentai.googleapis.com \
  speech.googleapis.com \
  modelarmor.googleapis.com \
  dlp.googleapis.com \
  bigquery.googleapis.com \
  firestore.googleapis.com \
  storage.googleapis.com \
  secretmanager.googleapis.com \
  logging.googleapis.com \
  texttospeech.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  --project="${PROJECT_ID}"

echo "==> Creating least-privilege Cloud Run runtime service account (${SA_EMAIL})..."
if ! gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud iam service-accounts create "${SA_NAME}" \
    --display-name="IDVA Demo Cloud Run Runtime SA" \
    --project="${PROJECT_ID}"
fi

for ROLE in \
  roles/aiplatform.user \
  roles/documentai.apiUser \
  roles/speech.client \
  roles/modelarmor.user \
  roles/dlp.user \
  roles/bigquery.dataViewer \
  roles/bigquery.jobUser \
  roles/datastore.user \
  roles/secretmanager.secretAccessor \
  roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="${ROLE}" \
    --quiet >/dev/null
done

echo "==> Granting self-signing TokenCreator role on ${SA_EMAIL} for keyless V4 GCS Signed URLs..."
gcloud iam service-accounts add-iam-policy-binding "${SA_EMAIL}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/iam.serviceAccountTokenCreator" \
  --project="${PROJECT_ID}" \
  --quiet >/dev/null

echo "==> Ensuring Cloud Build default compute SA can build from source (restricted GCP orgs)..."
COMPUTE_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
for CB_ROLE in \
  roles/cloudbuild.builds.builder \
  roles/storage.objectViewer \
  roles/artifactregistry.writer \
  roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${COMPUTE_SA}" \
    --role="${CB_ROLE}" \
    --quiet >/dev/null
done

echo "==> Creating GCS fixtures & signed-image bucket gs://${BUCKET_NAME}..."
if ! gcloud storage buckets describe "gs://${BUCKET_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud storage buckets create "gs://${BUCKET_NAME}" \
    --project="${PROJECT_ID}" \
    --location="${REGION}" \
    --uniform-bucket-level-access
fi
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectAdmin" \
  --quiet >/dev/null

echo "==> Creating Firestore Native database in ${REGION} (if not present)..."
gcloud firestore databases create \
  --project="${PROJECT_ID}" \
  --location="${REGION}" \
  --type=firestore-native 2>/dev/null || echo "Firestore default database already exists."

echo "==> Creating BigQuery dataset ${BQ_DATASET} in ${REGION}..."
bq --project_id="${PROJECT_ID}" --location="${REGION}" mk --dataset --exists "${BQ_DATASET}" 2>/dev/null || \
  bq --project_id="${PROJECT_ID}" --location="${REGION}" mk --dataset "${BQ_DATASET}" || true

echo "==> Creating Model Armor template ${MA_TEMPLATE} in ${REGION} (if not present)..."
gcloud model-armor templates describe "${MA_TEMPLATE}" \
  --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1 || \
gcloud model-armor templates create "${MA_TEMPLATE}" \
  --location="${REGION}" \
  --project="${PROJECT_ID}" \
  --pi-and-jailbreak-filter-settings-enforcement=enabled \
  --pi-and-jailbreak-filter-settings-confidence-level=medium-and-above \
  --basic-config-filter-enforcement=enabled \
  --malicious-uri-filter-settings-enforcement=enabled || \
  echo "NOTE: Confirm Model Armor template manually in Cloud Console if CLI flag syntax varies."

echo "==> Storing GEMINI_API_KEY in Secret Manager (for 100% synthetic Gemini Developer API showcase)..."
if ! gcloud secrets describe gemini-api-key --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud secrets create gemini-api-key --replication-policy="automatic" --project="${PROJECT_ID}"
fi
if [[ -n "${GEMINI_API_KEY:-}" ]]; then
  printf '%s' "${GEMINI_API_KEY}" | gcloud secrets versions add gemini-api-key --data-file=- --project="${PROJECT_ID}"
  echo "Added new secret version for gemini-api-key."
else
  echo "NOTE: GEMINI_API_KEY env var not set; add it via: printf '%s' \"\$KEY\" | gcloud secrets versions add gemini-api-key --data-file=- --project=${PROJECT_ID}"
fi

echo "==> Creating Document AI OCR processor in location 'us' (check output for DOCAI_PROCESSOR_ID)..."
echo "Run once via REST or Console: Document AI -> Create Processor -> Enterprise Document OCR (or Form Parser) in 'us', then set DOCAI_PROCESSOR_ID in .env"

echo "==> Sandbox bootstrap complete! Next steps:"
echo "  1. Fill DOCAI_PROCESSOR_ID in .env"
echo "  2. Run: uv run python scripts/verify_api_access.py"
echo "  3. Run: uv run python scripts/seed_data.py"
echo "  4. Run: ./infra/deploy_cloud_run.sh"
