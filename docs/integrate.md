# Integrate the AI Calling Agent

Copy this prompt into a coding agent in the host application's repository.

```text
Implement AI Calling using https://github.com/korrakiran/aicalling.
Inspect this app's auth, permissions, scheduler, database, CRM, existing
phone integrations, consent records and conventions. Reuse them. Map one
business, phone number and staff destination to this deployment. Keep
provider secrets and outbound permissions on the server.

Connect real availability to the booking module. Use the authoritative
scheduler's atomic reservation, slot uniqueness and a stable request key.
Never confirm until the reservation commits. Preserve explicit selection
and confirmation. Map CallSid and the returned reference to staff tools
for reconciliation. Verify customer identity before sharing private data.

Wire inbound Voice and ConversationRelay through the documented endpoints.
For outbound, check approved purpose, current consent, suppression lists,
calling hours and recipient on the host. Send the same approval ID and
request key on retries. Reconcile uncertain submissions before taking action.
Keep the AI disclosure and add any required notices or opt-out handling.

Update the host code, environment examples, setup docs and tests. Test
signatures, reconnects, interruptions, booking races, consent withdrawal,
duplicate events and staff transfer using fixtures. Report changes, tests
and remaining credentialed staging checks. Do not dial real people in tests.
```

## API contract

| Route | Caller | Purpose |
|---|---|---|
| POST /voice | Twilio form webhook | Register CallSid and return Connect TwiML |
| WSS /relay/{relay_id} | ConversationRelay | Setup, prompt and interrupt events, text or end replies |
| POST /action | Twilio Connect action | Interpret handoff data and return Dial or Hangup |
| POST /outbound | Private trusted host | Attempt one approved dial |
| GET /live and /ready | Monitoring | Process and database checks |

The host supplies `Authorization: Bearer <OUTBOUND_KEY>` and `Idempotency-Key: <stable-job-id>` for POST /outbound. IDs use 1–100 ASCII letters, digits, underscores or hyphens. Example body for a host-authorized request

```json
{"recipient":"+12025550103","approval_id":"approval-42","consent_verified":true}
```

The API trusts the credentialed host's attestation. It cannot check an external consent ledger. Keep this endpoint private, restrict destinations, and disable outbound unless these controls are active. A successful submission returns `call_sid`. This confirms provider acceptance only. Replaying an accepted request returns the same SID. A reused approval, inconsistent key or unresolved submission returns 409. A provider error may return 502. After any ambiguous failure, inspect Twilio call records and voice_outbound before issuing another approval. A reservation can survive a crash before dialing. This conservative tradeoff avoids blind retries.
