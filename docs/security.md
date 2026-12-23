# Security

This describes what the code does and where it stops. The project is a demonstration and has had no independent security review.

## Threats and controls

| Threat | Control |
|---|---|
| Reading another employee's records | Identity comes from the session. MCP tools have no employee ID parameter, and unknown parameters are rejected |
| A compromised agent or prompt | The model gets only read tools for the current employee. The backend's database role can't read those tables |
| Forged MCP calls | Every call needs a 60-second signed token, using a different key from sessions |
| Unwanted ticket creation | A write token is issued only after confirmation; the model isn't offered the tool |
| Prompt injection in messages | Checked before search and tools, by patterns and by the model |
| Prompt injection in documents | Retrieved text is marked as data; suspicious passages are dropped and recorded |
| Invented answers | Citations and figures are checked against the evidence |
| SQL injection | Parameterised queries only. No tool accepts SQL |
| Cross-site requests | SameSite=Strict cookie and a same-origin API |
| Script injection in answers | Markdown is rendered without raw HTML; a content security policy is set |
| Password guessing | Argon2id, limits per employee and address, and the same error for unknown IDs |
| Leaked secrets | Kept in `.env`, which Git ignores; answers are checked for leaks |

## Personal data

Phone numbers, email addresses, card numbers, Aadhaar, PAN and similar values are removed before a message is stored or sent to the model, and again before a reply is shown. Shared mailboxes on an allowlist are kept.

This uses patterns, so it **does not detect names, addresses or free-text health details**.

With Claude enabled, the cleaned message, recent conversation, policy passages and the tool results needed for the answer are sent to Anthropic.

## Logging

Logs are JSON with a request ID. They hold event names, tool names, status and duration, not message text or tool contents. Security events and an audit log are stored in PostgreSQL and are readable by administrators through the API.

## Demo sign-in

It is real authentication, with these limits:

- One shared demo password, set by you
- No single sign-on, multi-factor login, password reset or lockout beyond rate limits
- Signing out clears the cookie, but a copied token works until it expires (30 minutes)

## Before real use

1. Replace demo sign-in with company single sign-on.
2. Serve over HTTPS with `ENVIRONMENT=production` and `COOKIE_SECURE=true`.
3. Encrypt traffic to PostgreSQL and the MCP server if they leave one host.
4. Keep secrets in a secret manager and rotate them.
5. Move rate limits to shared storage.
6. Set retention periods for chats and logs; nothing is deleted automatically.
7. Test the guardrails against the live model, and commission a security review.
