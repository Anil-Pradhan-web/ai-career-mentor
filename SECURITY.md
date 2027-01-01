# 🛡 Security Policy

<div align="center">

[README](README.md) · [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [MIT License](LICENSE)

</div>

## Supported versions

Security fixes are applied to the latest code on the `main` branch. Please test
against the latest `main` before reporting an issue.

## Reporting a vulnerability

> [!IMPORTANT]
> **Please do not open a public GitHub issue for security vulnerabilities.**
> Report it privately so it can be fixed before disclosure.

Preferred channel: use GitHub's private vulnerability reporting on this
repository:

1. Go to the **Security** tab of
   [Anil-Pradhan-web/ai-career-mentor](https://github.com/Anil-Pradhan-web/ai-career-mentor/security)
   and click **Report a vulnerability**.
2. Include a description of the issue, steps to reproduce, affected
   endpoints/files, and the potential impact.
3. If possible, include a minimal proof of concept. Do not include real user
   data or real API keys.

Alternative: email the maintainer at **anilpradhan9644@gmail.com** with the
subject `[SECURITY] ai-career-mentor`.

What to expect:

- Acknowledgement within a few days.
- An assessment of severity and next steps.
- Credit in the fix or release notes if you would like to be named.

Please give us a reasonable window to fix the issue before publicly disclosing
it.

## Scope

In scope:

- Authentication and authorisation flaws (JWT handling, refresh tokens, Google
  OAuth, user data isolation).
- Injection issues, SSRF in URL fetching, path traversal, file upload handling.
- Exposure of secrets, tokens, or personal data (PII redaction gaps).
- Rate-limit or quota bypasses on AI endpoints.
- Dependency vulnerabilities with a realistic exploit path in this app.

Out of scope:

- Findings that require a compromised local machine, browser extension, or
  physical access.
- Missing hardening headers or best-practice suggestions without a concrete
  exploit.
- Denial of service through deliberately expensive AI requests without a
  practical bypass of the existing quotas/rate limits.
- Automated scanner output without evidence of exploitability.

## For contributors

- Never commit `.env` files, API keys, database dumps, or personal data.
- Use `.env.example` files with placeholders only.
- If you suspect you accidentally committed a secret, treat it as compromised:
  rotate the key immediately and open a private report.
- Backend tests must not depend on real network calls or real credentials.
