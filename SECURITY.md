# Security policy

Report suspected vulnerabilities privately through GitHub's **Security → Report a vulnerability** when enabled, or contact the repository owner through a private channel. Do not file public issues with credentials, sensitive project information or patient data. Include the affected revision, impact and a minimal reproduction using synthetic data.

Treat a committed key as compromised. Revoke it at the issuer, review usage and billing, issue a replacement, update secret stores and confirm the old key is disabled. Removing a file from the current tree cannot invalidate a credential. Coordinate history changes and clone cleanup with maintainers using [GitHub's guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

Use synthetic or public research data only. Avoid patient identifiers, private clinical records and material lacking sharing permissions. Project history retains citations, excerpts and decisions after withdrawal. Restrict backups and exports accordingly. Use individual, revocable access keys and keep administrative keys out of frontend deployments. Review hosting permissions and third-party AI settings before enabling real workspaces.
