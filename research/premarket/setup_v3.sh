#!/usr/bin/env bash
# Run in Google Cloud Shell under the Drive owner's account.
# Creates an isolated project without billing or downloadable keys.
set -euo pipefail
P="ultimate-v3-$(openssl rand -hex 6)"
echo "Project: $P"
gcloud projects create "$P" --name="Ultimate V3 Drive reader"
N=$(gcloud projects describe "$P" --format='value(projectNumber)')
[[ "$N" =~ ^[0-9]+$ ]]
gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com drive.googleapis.com --project="$P"
SA="v3-drive-reader@$P.iam.gserviceaccount.com"
gcloud iam service-accounts create v3-drive-reader --project="$P" --display-name="V3 archive reader"
pool=(--project="$P" --location=global)
gcloud iam workload-identity-pools create ultimate-v3 "${pool[@]}" --display-name="V3 integration"
REF=refs/heads/integration/v3-private-input-20261220
WF="shdmfpsj-beep/krx-auto-scanner/.github/workflows/v3_frozen_check.yml@$REF"
COND="assertion.repository_id=='1411439822' && assertion.repository_owner_id=='340006213' && assertion.ref=='$REF' && assertion.workflow_ref=='$WF' && assertion.event_name=='push'"
gcloud iam workload-identity-pools providers create-oidc github "${pool[@]}" --workload-identity-pool=ultimate-v3 \
 --issuer-uri=https://token.actions.githubusercontent.com \
 --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id" --attribute-condition="$COND"
member="principalSet://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/ultimate-v3/attribute.repository_id/1411439822"
for delay in 0 5 10 20 40 60; do
 sleep "$delay"
 if gcloud iam service-accounts add-iam-policy-binding "$SA" --project="$P" --role=roles/iam.workloadIdentityUser --member="$member" --quiet >/dev/null; then
   echo "V3_READY $P $N"
   exit 0
 fi
done
echo "Setup incomplete for $P" >&2
exit 1
