#!/usr/bin/env bash
# Deploy TWO cleanly separated Cloud Run services from source (zero local Docker needed):
#   1. idva-a2a    : IAM-authenticated ONLY (--no-allow-unauthenticated, NO IAP) so Gemini Enterprise
#                    can invoke /a2a/executive and /a2a/care via gcp-sa-discoveryengine roles/run.invoker.
#   2. idva-studio : Presenter Browser Tab B behind IAP / presenter auth gate (Voice Studio & Public Guide).
set -euo pipefail

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID in .env}"
REGION="${GCP_REGION:-us-central1}"
SA_EMAIL="${RUNTIME_SERVICE_ACCOUNT:-idva-demo-runtime@${PROJECT_ID}.iam.gserviceaccount.com}"
PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')"
GE_SA="service-${PROJECT_NUMBER}@gcp-sa-discoveryengine.iam.gserviceaccount.com"

COMMON_ENV_VARS="DEMO_MODE=LIVE,DEMO_STORY_NOW=${DEMO_STORY_NOW:-2027-01-13T20:30:00-06:00},GCP_PROJECT_ID=${PROJECT_ID},GCP_REGION=${REGION},GCP_AGENT_PLATFORM_LOCATION=${GCP_AGENT_PLATFORM_LOCATION:-us},GCS_FIXTURES_BUCKET=${GCS_FIXTURES_BUCKET:-${PROJECT_ID}-fixtures},BQ_DATASET=${BQ_DATASET:-idva_demo},DOCAI_LOCATION=${DOCAI_LOCATION:-us},DOCAI_PROCESSOR_ID=${DOCAI_PROCESSOR_ID:-},STT_LOCATION=${STT_LOCATION:-us},STT_MEDICAL_MODEL=${STT_MEDICAL_MODEL:-medical_dictation},MODEL_ARMOR_LOCATION=${MODEL_ARMOR_LOCATION:-us-central1},MODEL_ARMOR_TEMPLATE_ID=${MODEL_ARMOR_TEMPLATE_ID:-idva-demo-guardrails},ENTERPRISE_GEMINI_MODEL=${ENTERPRISE_GEMINI_MODEL:-gemini-3.8-flash},MEDGEMMA_MODEL=${MEDGEMMA_MODEL:-medgemma-2},MEDGEMMA_LOCATION=${MEDGEMMA_LOCATION:-us-central1},DECISIONS_MODEL=${DECISIONS_MODEL:-gemini-decision-1},LIVE_MODEL=${LIVE_MODEL:-gemini-4-live},LIVE_TRANSLATE_MODEL=${LIVE_TRANSLATE_MODEL:-gemini-4-live-translate},LIVE_TRANSLATE_VOICE_ES=${LIVE_TRANSLATE_VOICE_ES:-Aoede},LIVE_TRANSLATE_VOICE_EN=${LIVE_TRANSLATE_VOICE_EN:-Kore},SIGNED_URL_TTL_SECONDS=${SIGNED_URL_TTL_SECONDS:-7200}"

echo "==> 1/2 Deploying IAM-only A2A service: idva-a2a (NO IAP — invoked by Gemini Enterprise)..."
gcloud run deploy idva-a2a \
  --source . \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --no-allow-unauthenticated \
  --quiet \
  --timeout=3600 \
  --session-affinity \
  --min-instances=1 \
  --max-instances=3 \
  --set-env-vars="APP_ENTRY=app.main_a2a:app,${COMMON_ENV_VARS}" \
  --set-secrets="GEMINI_API_KEY=gemini-api-key:latest"

echo "==> Granting roles/run.invoker on idva-a2a to Discovery Engine / Gemini Enterprise service agent (${GE_SA})..."
gcloud run services add-iam-policy-binding idva-a2a \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --member="serviceAccount:${GE_SA}" \
  --role="roles/run.invoker"

A2A_URL="$(gcloud run services describe idva-a2a --project="${PROJECT_ID}" --region="${REGION}" --format='value(status.url)')"
echo "==> Updating A2A_BASE_URL=${A2A_URL} on idva-a2a..."
gcloud run services update idva-a2a \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --update-env-vars="A2A_BASE_URL=${A2A_URL}"

echo "==> 2/2 Deploying Presenter Studio service: idva-studio (Cloud Run direct IAP enabled)..."
PRESENTER_EMAIL="${PRESENTER_EMAIL:-$(gcloud config get-value account 2>/dev/null || true)}"
IAP_SA="service-${PROJECT_NUMBER}@gcp-sa-iap.iam.gserviceaccount.com"

STUDIO_SECRETS="GEMINI_API_KEY=gemini-api-key:latest"
# Attach Federal VA Lighthouse Sandbox secrets when provisioned in Secret Manager
for VA_MAP in \
  "VA_CONFIRMATION_API_KEY=va-confirmation-api-key:latest" \
  "VA_REFERENCE_DATA_API_KEY=va-reference-data-api-key:latest" \
  "VA_BENEFITS_INTAKE_API_KEY=va-benefits-intake-api-key:latest" \
  "VA_VERIFICATION_CLIENT_ID=va-verification-client-id:latest" \
  "VA_VERIFICATION_CLIENT_SECRET=va-verification-client-secret:latest" \
  "VA_CLAIMS_CLIENT_ID=va-claims-client-id:latest" \
  "VA_CLAIMS_CLIENT_SECRET=va-claims-client-secret:latest" \
  "VA_CCG_CLIENT_ID=va-ccg-client-id:latest" \
  "VA_CCG_PRIVATE_KEY_PEM=va-ccg-private-key:latest" \
  "VA_FHIR_PATIENT_HEALTH_CLIENT_ID=va-fhir-patient-health-client-id:latest" \
  "VA_FHIR_CLINICAL_DATA_CLIENT_ID=va-fhir-clinical-data-client-id:latest"; do
  SECRET_ID="${VA_MAP#*=}"
  SECRET_ID="${SECRET_ID%%:*}"
  if gcloud secrets describe "${SECRET_ID}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    STUDIO_SECRETS="${STUDIO_SECRETS},${VA_MAP}"
  fi
done

gcloud beta run deploy idva-studio \
  --source . \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --no-allow-unauthenticated \
  --iap \
  --quiet \
  --timeout=3600 \
  --session-affinity \
  --min-instances=1 \
  --max-instances=3 \
  --set-env-vars="APP_ENTRY=app.main_studio:app,A2A_BASE_URL=${A2A_URL},VA_SANDBOX_BASE_URL=${VA_SANDBOX_BASE_URL:-https://sandbox-api.va.gov},VA_CCG_KEY_ID=${VA_CCG_KEY_ID:-},${COMMON_ENV_VARS}" \
  --set-secrets="${STUDIO_SECRETS}"

echo "==> Granting roles/run.invoker to IAP service agent (${IAP_SA}) on idva-studio..."
gcloud run services add-iam-policy-binding idva-studio \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --member="serviceAccount:${IAP_SA}" \
  --role="roles/run.invoker"

if [[ -n "${PRESENTER_EMAIL}" ]]; then
  echo "==> Granting roles/iap.httpsResourceAccessor to presenter (${PRESENTER_EMAIL}) on idva-studio..."
  gcloud beta iap web add-iam-policy-binding \
    --project="${PROJECT_ID}" \
    --resource-type=cloud-run \
    --region="${REGION}" \
    --service=idva-studio \
    --member="user:${PRESENTER_EMAIL}" \
    --role="roles/iap.httpsResourceAccessor"
fi

STUDIO_URL="$(gcloud run services describe idva-studio --project="${PROJECT_ID}" --region="${REGION}" --format='value(status.url)')"
echo "==> Updating STUDIO_BASE_URL & OAUTH_REDIRECT_BASE_URL=${STUDIO_URL} on idva-studio..."
gcloud run services update idva-studio \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --update-env-vars="STUDIO_BASE_URL=${STUDIO_URL},OAUTH_REDIRECT_BASE_URL=${STUDIO_URL}"

echo ""
echo "=================================================================="
echo " DEPLOYMENT COMPLETE"
echo "  idva-a2a    (Gemini Enterprise IAM only): ${A2A_URL}"
echo "  idva-studio (Presenter Tab B — bind IAP): ${STUDIO_URL}"
echo ""
echo " VA Developer Portal OAuth Callback URLs (/sandbox-access forms):"
echo "  Verification v2: ${STUDIO_URL}/auth/va/verification/callback"
echo "  Claims v1:       ${STUDIO_URL}/auth/va/claims/callback"
echo "=================================================================="
echo "Next: run ./infra/register_ge_agents.sh to verify Agent Cards & register both agents in Gemini Enterprise."
