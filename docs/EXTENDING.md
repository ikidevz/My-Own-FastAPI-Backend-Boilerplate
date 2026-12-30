# Openings (not implemented)

## Multi-factor authentication
`app/features/auth/mfa.py::check` runs on every login, and the request already accepts `otp`.
Add: encrypted TOTP secrets and hashed recovery codes (migration), enrol and confirm routes,
rejection of reused codes, and failed codes counted towards lockout.

## AI features (standard, section 12)
Put each in `app/features/<name>/`. Reuse `require(...)` for access, `rate_limit` for request
limits and `audit.record` for activity. Still to add: token and cost limits, output validation,
a tool allow-list, redaction before text leaves your system, and human approval for actions
that matter. Treat model output and retrieved text as untrusted input.
