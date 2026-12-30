# Phase 14 · Nigeria business beta

## Where to start

[Homepage](https://medintel.dev/) · [Research library](https://medintel.dev/library) · [Manufacturer onboarding](https://app.medintel.dev/workspace#manufacturer) · [Pilot enrolment](https://app.medintel.dev/workspace#pilot) · [Professional listing](https://app.medintel.dev/workspace#specialists)

New users sign up with an email address and password. Existing usernames and researcher IDs still work. The browser derives an internal alias using the lowercased email. This is an unverified login identifier. It is possible to register another person's address. Never use this identifier for account linking, directory verification, notifications or account recovery. Store a single-use recovery code from Account settings. Google OAuth and verified email delivery require separate setup. Require mailbox verification before any paid rollout.

## Manufacturer onboarding and documents

Choose Manufacturing, industry and site when creating a project. Review assumptions in the route and save. In Manufacturer, open the industry document check. Scan an English PNG or JPEG under 5 MB, or paste extracted text. The scanner downloads pinned Tesseract.js assets from jsDelivr, checks their hashes and recognises text on the device. A missing keyword is a prompt to inspect the source. A matching keyword does not establish document completeness, validity or agency acceptance. The scanner does not open encrypted PDFs. Keep the original and follow the [registration guide](PHASE13.md).

## Teams and appointments

Open **Teams and services**. An owner can start one board with up to ten additional seats. Each invitation works once, lasts 48 hours and replaces the previous code. Share codes privately. Viewers read the board and editors can revise it. Save changes before leaving the panel. Projects and evidence vaults remain private. Remove a member or revoke an unused code to stop further access.

Professionals can submit a listing for review. A designated operator must independently match the person to their issuing body's public record, confirm current scope, record the verification reference and set an expiry no later than the credential expiry. Check the applicant outside the workspace. Never rely on a display name, account email or a submitted credential number alone. Use an authorised database session for the private review queue. Record the operator reference in checked_by, the audit reference in verification_record and the expiry in checked_until on the matching mi_lab.professionals row. Leave these blank until verification. Clear checked_until to suspend a listing. Do not put supporting records in Git.

Eligible providers can receive 30-minute booking requests in West Africa Time. Users can request up to three future slots in the next 60 days. The provider confirms or cancels in Consultations. Check the app for status. There is no external calendar synchronisation or automated messaging. Withdrawing a profile removes its linked appointments.

## Pilot

Share the pilot link directly with consenting manufacturers. Users opt in, work through a fictional product route and report task outcome, minutes and ease of use. Withdrawal deletes the pilot record. Use this for internal usability evaluation only. The independent neonatal expert pilot has separate credentials and data.

## Paystack test configuration

The beta remains free. The Plan tab simulates a manually renewed 30-day period using a sample ₦1,000 test transaction. The value is illustrative. There is no recurring debit or live plan. Set PAYSTACK_TEST_SECRET in the Supabase Edge Function secrets manager, never in browser code, Git or chat. The handler rejects live keys. Test checkout uses a synthetic email. Return to Plan in the same tab, sign in again and verify the transaction. The server checks the account-bound reference, test domain, success, currency, amount and customer before recording access. Repeat verification is idempotent. Without a test key the button stays disabled. [Paystack transaction API](https://paystack.com/docs/api/transaction/)

## Operations

Apply [phase14.sql](../infra/phase14.sql) once after Phase 13. Deploy lab-register and lab-billing from infra/register and infra/billing with gateway token checking disabled. Billing verifies the user's bearer token inside the handler. The anonymous registration handler retains its own controls. Publish only the output of scripts/lab_build.py.

Use node beta/phase14.test.mjs, node beta/lab-flow.test.mjs and node scripts/test_billing.mjs on Node 24. Use tests/phase14.sql exclusively in a fresh CI database. It creates its own temporary roles and simulated accounts and rolls back. The optional scripts/test_phase14.py integration test creates two disposable accounts and removes them after testing. No real professional or participant is required.
