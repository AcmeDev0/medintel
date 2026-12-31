# Workspace authentication

The standard build supports username accounts and invitations. No checkout or payment provider is needed. Identity and project authorisation use Supabase. Deploy the lab-account function from infra/account/index.ts with the workspace origin for your installation. The handler checks the bearer token with Auth and only assigns the researcher role to a confirmed, non-internal identity. Keep email confirmation on. Never expose service keys in the web build.

## Email

1. In [Resend](https://resend.com/domains), choose the free tier and verify the sender domain using the exact records in the domain dashboard. For medintel.dev these are a DKIM TXT record at resend._domainkey and CNAME records at rsend and send. Other accounts may receive different names and values. Preserve existing inbound mail records. Restrict the sending key to this domain.
2. In [Supabase SMTP](https://supabase.com/dashboard/project/_/auth/smtp), set MedIntel as sender, accounts@medintel.dev as address, smtp.resend.com on port 465, username resend and the sending key as password. Keep credentials in the provider console only. Set rate limits within the free quota.
3. Enable the email provider and email confirmation. In Authentication → Emails → Templates use these subjects and code templates. Keep a short code expiry and check the saved source after reloading each editor.

   | Template | Subject | Action |
   | --- | --- | --- |
   | Confirm sign up | Verify your MedIntel email | verify your email and set a password |
   | Magic link or OTP | Your MedIntel verification code | verify your email and set a password |
   | Reset password | Reset your MedIntel password | reset your password |

   Replace SUBJECT and ACTION with the matching row. Keep the Supabase token expression intact.

   ```html
   <h2>SUBJECT</h2>
   <p>Enter this one-time code in the MedIntel workspace to ACTION.</p>
   <p style="font-size:28px;letter-spacing:4px"><strong>{{ .Token }}</strong></p>
   <p>Never share this code. If you did not request it, ignore this email.</p>
   ```

4. Set LAB_MAIL_READY=yes for scripts/lab_build.py only after setup. Verify new signup, expired and reused codes, existing mailbox, password recovery and old password rejection with a consenting test inbox. Test before public release. The email flow verifies possession before setting a password. Legacy usernames use a separate recovery code. No automatic migration of historical aliases.

## Google

Create a Web application client for MedIntel in Google Auth Platform with basic identity scopes. Set the origin to https://app.medintel.dev and redirect URI to the exact Supabase callback shown in the Google provider panel. Add https://app.medintel.dev/workspace to Supabase’s redirect allowlist. Set the client ID and secret in Supabase only. Enable the provider in Supabase and test with an authorised account before opening access to all users. Test cancelled sign-in, callback replay, new account project isolation and sign-out. The button follows the public provider settings. The browser keeps a short-lived PKCE verifier in session storage.

### Live redirect check

Set `LAB_URL`, `LAB_PUBLISHABLE_KEY` and `LAB_GOOGLE_CLIENT_ID` for the deployment. Set `LAB_ORIGIN` if the workspace is hosted outside app.medintel.dev. Run `python scripts/check_google_auth.py` to check the public provider settings and the redirect to Google. The check stops before Google consent and never needs a client secret.

For an end-to-end test, use a consenting test account in the same browser tab. Verify the return to the workspace, open a private test project, sign out, and sign back in to confirm the same project is available. Check isolation separately with `scripts/test_cloud_lab.py` and dedicated disposable test accounts.

## Manufacturer assistant

The chat uses an in-browser intent classifier and deterministic product rules. Agency text comes from the existing Nigerian planner. Optional MiniLM similarity selects a related item from that route. A similarity score cannot validate a legal requirement. Review the source and its date with a qualified professional. The assistant cannot submit a registration, make payments or contact third parties. Dictation uses the browser speech service with consent. No raw audio is stored by MedIntel.

See [Resend SMTP](https://resend.com/docs/send-with-supabase-smtp), [email codes](https://supabase.com/docs/guides/auth/auth-email-passwordless) and [Google OAuth](https://supabase.com/docs/guides/auth/social-sign-in/auth-google).
