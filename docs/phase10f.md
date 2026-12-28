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

The script checks [Azure subscription policies](https://learn.microsoft.com/en-us/rest/api/resources/subscriptions/get?view=rest-resources-2022-12-01) and requires an enabled student quota with spending limit on. An unfamiliar quota ID stops setup for manual inspection. It creates only rg-medintel-staging in Germany West Central (Frankfurt) and checks existing tags on repeat runs. It never changes the default subscription. Check permitted regions before applying. An empty group can be left unused.

The staging group's location is for its metadata. Both test resources run in Spain Central. Azure rejected environment creation in Germany West Central during preflight even though the regional usage report showed a free slot. Check the subscription policy and run what-if before changing regions. The environment omits the optional log destination because Azure rejected the literal value none. No Log Analytics workspace is provisioned.

## Verified Express deployment on 28 December 2026

Azure created an Express environment. The initial job deployment failed because this tier does not support jobs. Use the [HTTP test template](../infra/azure/smoke.bicep). The older --verify command in azure_student.py applies only to job executions on compatible tiers.

Deployment medintel-express-f2b603e succeeded in Spain Central. It used template revision f2b603e and the pinned public application source at 52308f4. The container verified the archive checksum, then passed production startup, health, readiness, UI, project authentication, CORS and shutdown checks. The startup probe received HTTP 200 on 28 December at 06:59:42 UTC. Azure returned no latestReadyRevisionName, so verify the application log and probe response before counting a run as passed.

The app runs one CPU and 2 GiB per replica with zero to one replicas. Only the static success message is served over internal ingress after the loopback API exits. The test starts on a cold boot. It requires outbound access to GitHub and PyPI and uses disposable SQLite. It does not test model retrieval, public DNS, persistent cloud data or the live review system. CI separately builds and tests the Docker image without external networking and tests PostgreSQL with pgvector.

## Repeating the check

Review student credit, spending limit, [Consumption allowance](https://azure.microsoft.com/en-us/pricing/details/container-apps/) and regional quotas first. In Bash from the checkout use the subscription ID from the initial setup. Update the source commit, checksum and success message together to test a new revision. An unchanged deployment may reuse an existing instance.

```bash
g=rg-medintel-staging
app=medintel-source-smoke
template=infra/azure/smoke.bicep
python3 scripts/azure_student.py "$sid" --apply &&
az deployment group what-if --subscription "$sid" -g "$g" -f "$template"
```

Proceed only for expected changes to medintel-smoke-env and medintel-source-smoke. The first deployment requires the Microsoft.App provider. Do not add public ingress, credentials, paid profiles or a log workspace.

```bash
az deployment group create --subscription "$sid" -g "$g" -f "$template" --query properties.provisioningState
az containerapp show --subscription "$sid" -g "$g" -n "$app" --query 'properties.[configuration.ingress.external,template.scale.minReplicas,template.scale.maxReplicas]'
az containerapp logs show --subscription "$sid" -g "$g" -n "$app" --tail 100 --format text
```

Check for false, 0 and 1 in that order. Capture fresh checksum, test result and HTTP probe lines while a replica is active. If logs are unavailable after scale-down, do not treat the deployment status alone as a passing test. To roll back a failed change, preview and redeploy the last verified template. Check actual credit usage after billing data settles.

## Before deploying the API

- Confirm the offer permits the intended use. Restrict the student environment to research and testing. Check regional quotas, credit expiry, forecast charges and budget alerts before starting compute. Review fresh costs before any paid upgrade.
- Build from a reviewed commit. Start with internal ingress on port 8000, one replica maximum, production configuration and dedicated staging credentials. Keep secrets in Azure secret storage. Use an isolated TLS PostgreSQL database with pgvector. Never point staging at the review database.
- The image includes public research metadata and the retrieval model. Full texts, local vector stores and user files need a separate persistent storage plan. Check permissions, re-indexing, restore and restart behavior with disposable data.
- Verify /health and /ready, project isolation, access controls, rate limits and retrieval latency before any public rollout. Review the expert decisions and resolve disagreements separately. Keep the previous image digest for rollback.

## Domain registration

The student registration for medintel.dev expires on 28 December 2027. Automatic renewal is off. Review the renewal price and renew manually before expiration if the domain is still needed. Registration does not route traffic. Keep the review pilot URL stable during staging.
