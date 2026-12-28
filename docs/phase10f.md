# Phase 10F · Azure student staging

The [closed review pilot](../review_portal/README.md) stays on its existing Vercel and Supabase services. Leave Render paused. A push runs CI only for this Azure setup. It does not activate a subscription, publish a container, change DNS or migrate reviews.

## Initial setup

1. Open [GitHub Education](https://education.github.com/pack) and follow the Microsoft Azure student offer. Complete [academic verification](https://azure.microsoft.com/en-us/free/students/). Check the remaining credit, expiry and spending limit in Azure. Stop if prompted to upgrade or add a payment method.
2. In Azure Cloud Shell choose Bash without a storage account. Upload only [azure_student.py](../scripts/azure_student.py). Use the subscription ID shown under Subscriptions. The first command below only reads state.

```bash
read -rp "Student subscription ID " sid
python3 azure_student.py "$sid"
python3 azure_student.py "$sid" --apply
```

The script checks [Azure subscription policies](https://learn.microsoft.com/en-us/rest/api/resources/subscriptions/get?view=rest-resources-2022-12-01) and requires an enabled student quota with spending limit on. An unfamiliar quota ID stops setup for manual inspection. It creates only rg-medintel-staging in North Europe (Ireland) and checks existing tags on repeat runs. It never changes the default subscription. Check permitted regions before applying. An empty group can be left unused.

## Disposable deployment test

Run `python -m scripts.staging_smoke` from the repository root as a standalone process. CI also runs this inside the image without external networking, with one CPU and 2 GiB of memory. It launches Uvicorn on loopback, checks health, readiness, the home page, framing protection, production schema visibility, project authentication and allowed origins, then exits. It uses a fresh SQLite workspace and a random in-memory key. PostgreSQL and vector integration run separately in CI.

The [Azure job](../infra/azure/smoke.bicep) has no public endpoint, schedule, cloud credentials or persistent volumes. The manual job runs one replica with a 180-second timeout and no retries. CI compiles the template without signing into Azure. Render automatic deployments are disabled in the blueprint. Do not provision the blueprint.

For a live test, first confirm the spending limit, remaining student credit, regional availability and unused [Consumption grant](https://azure.microsoft.com/en-us/pricing/details/container-apps/). Usage over the grant is billable. Require an empty dedicated staging group on the first deployment and inspect any existing job or environment before reusing it. Check Microsoft.App registration. Publish only the reviewed, CI-tested image to a public GHCR package after approving publication. CI does not publish it. Record the registry digest and commit. In Bash from the repository root with Azure CLI and the containerapp extension installed, preview with the subscription ID from initial setup.

```bash
python3 scripts/azure_student.py "$sid" --apply &&
read -rp "Tested GHCR digest (64 hex characters) " digest &&
[[ "$digest" =~ ^[a-f0-9]{64}$ ]] &&
az deployment group what-if --subscription "$sid" -g rg-medintel-staging \
  --template-file infra/azure/smoke.bicep --parameters digest="$digest"
```

Proceed only for the two expected staging resources. Stop on unexpected changes or costs.

```bash
python3 scripts/azure_student.py "$sid" --apply &&
az deployment group create --subscription "$sid" -g rg-medintel-staging \
  --template-file infra/azure/smoke.bicep --parameters digest="$digest" &&
execution=$(az containerapp job start --subscription "$sid" -g rg-medintel-staging -n medintel-smoke --query name -o tsv) &&
python3 scripts/azure_student.py "$sid" --verify "$execution" "$digest"
```

The verifier checks the returned execution name, success status, image digest and command. It polls for five minutes and never starts another job. On timeout or CLI failure, inspect the existing run and retry only the verification command. Record the result, duration and actual usage. A successful deployment alone does not prove the job ran. This synthetic test does not validate data durability, expert decisions, model quality or public routing.

## Before deploying the API

- Confirm the offer permits the intended use. Restrict the student environment to research and testing. Check regional quotas, credit expiry, forecast charges and budget alerts before starting compute. Review fresh costs before any paid upgrade.
- Build from a reviewed commit. Start with internal ingress on port 8000, one replica maximum, production configuration and dedicated staging credentials. Keep secrets in Azure secret storage. Use an isolated TLS PostgreSQL database with pgvector. Never point staging at the review database.
- The image includes public research metadata and the retrieval model. Full texts, local vector stores and user files need a separate persistent storage plan. Check permissions, re-indexing, restore and restart behavior with disposable data.
- Verify /health and /ready, project isolation, access controls, rate limits and retrieval latency before any public rollout. Review the expert decisions and resolve disagreements separately. Keep the previous image digest for rollback.

## Domain shortlist

Vercel registrar lookup on 28 December 2026 reported medintel.dev, medintelresearch.me and medintelafrica.tech available. The exact medintel.me, medintel.tech and medintel.app were unavailable. Availability can change. Check the [student pack](https://education.github.com/pack) partner checkout for eligibility, zero initial cost, renewal pricing and auto-renewal before registration. Keep the existing reviewer URL stable.
