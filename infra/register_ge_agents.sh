#!/usr/bin/env bash
# Verify live A2A Agent Cards on idva-a2a and print exact Gemini Enterprise registration steps.
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:-idva-veterans-homes-demo}"
REGION="${GCP_REGION:-us-central1}"
A2A_URL="${A2A_BASE_URL:-$(gcloud run services describe idva-a2a --project="${PROJECT_ID}" --region="${REGION}" --format='value(status.url)')}"
TOKEN="$(gcloud auth print-identity-token)"

echo "==> Verifying Agent Card #1: IDVA Five-Home Executive (${A2A_URL}/a2a/executive/.well-known/agent.json)"
curl -fsSL -H "Authorization: Bearer ${TOKEN}" "${A2A_URL}/a2a/executive/.well-known/agent.json" | python3 -m json.tool | head -n 45

echo ""
echo "==> Verifying Agent Card #2: IDVA Care Companion (${A2A_URL}/a2a/care/.well-known/agent.json)"
curl -fsSL -H "Authorization: Bearer ${TOKEN}" "${A2A_URL}/a2a/care/.well-known/agent.json" | python3 -m json.tool | head -n 45

cat <<EOF

===============================================================================
GEMINI ENTERPRISE A2A + A2UI v0.9 REGISTRATION CHECKLIST
===============================================================================
Open Google Cloud Console -> Gemini Enterprise -> Agents -> Register A2A Agent:

1. Agent 1: "IDVA Five-Home Executive"
   - Agent Card URL: ${A2A_URL}/a2a/executive/.well-known/agent.json
   - Starter Prompts (pre-stage so zero live typing happens on stage):
     * "Show today's five-home executive dashboard across LaSalle, Quincy, Manteno, Anna, and Chicago"
     * "Switch to Business Office view and check Ray Delgado's VA rating alert"
     * "Filter to Quincy and show long-term care vs. domiciliary occupancy"

2. Agent 2: "IDVA Care Companion"
   - Agent Card URL: ${A2A_URL}/a2a/care/.well-known/agent.json
   - Starter Prompts:
     * "Review Ray Delgado's Hines VA hospital discharge packet and Know Me card"
     * "Show Ray Delgado's 28-day weight trend and bilingual call summary for Carmen"
     * "Assemble Ray Delgado's federal VA survey binder"
     * "Compare LaSalle and Manteno dementia de-escalation policies"

3. Verify IAM binding (already applied by deploy_cloud_run.sh):
   - roles/run.invoker on idva-a2a granted to service-PROJECT_NUMBER@gcp-sa-discoveryengine.iam.gserviceaccount.com
   - A2UI v0.9 Extension URI: https://a2ui.org/a2a-extension/a2ui/v0.9
   - Catalog ID: https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json
===============================================================================
EOF
