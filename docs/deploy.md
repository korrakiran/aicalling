# Deployment and operations

## PostgreSQL or Supabase

Use a private schema and the same search path for all roles. Run `python -m calling.db` with DATABASE_URL set to a migration owner's TLS connection string. Use a separate non-owner runtime role. The schema enables row-level security and revokes public grants. The following one-time example assumes a pre-created role called voice_runtime, schema USAGE and one isolated business. Adapt schema names, review default Supabase grants and keep these tables outside the client Data API.

```sql
GRANT SELECT ON voice_slots TO voice_runtime;
GRANT SELECT, INSERT, UPDATE ON voice_calls, voice_outbound TO voice_runtime;
GRANT SELECT, INSERT ON voice_bookings TO voice_runtime;
GRANT USAGE ON SEQUENCE voice_bookings_reference_seq TO voice_runtime;
CREATE POLICY assistant_calls ON voice_calls TO voice_runtime USING (true) WITH CHECK (true);
CREATE POLICY assistant_jobs ON voice_outbound TO voice_runtime USING (true) WITH CHECK (true);
CREATE POLICY assistant_slots ON voice_slots FOR SELECT TO voice_runtime USING (true);
CREATE POLICY assistant_bookings ON voice_bookings TO voice_runtime USING (true) WITH CHECK (true);
```

Use a scheduler role to populate one row per available appointment start. The demo seed script inserts three slots for the following day. For a disposable demo database you can add another batch with

```sql
INSERT INTO voice_slots(starts_at)
SELECT date_trunc('hour', now()) + n * interval '1 hour'
FROM generate_series(48, 50) AS n ON CONFLICT DO NOTHING;
```

The default schema protects a single resource at a given start time. Define nonoverlapping slots. When integrating an existing scheduling system, implement [booking.py](../calling/booking.py) against its authoritative calendar with equivalent uniqueness and idempotency. A CallSid identifies the request, not the customer's identity. Staff can look up an uncertain outcome in voice_bookings by request_key before rebooking.

## FastAPI on Render or another container host

Build the Dockerfile as a public HTTPS service with WebSocket upgrades enabled. Use the supplied command or set `uvicorn calling.app:app --host 0.0.0.0 --port "$PORT" --ws-max-size 16384 --no-access-log`. Allow only Twilio webhook and relay traffic on public routes. Put /outbound behind a private gateway with host authorization. Keep Compose's development settings local.

| Variable | Production value |
|---|---|
| DATABASE_URL | Restricted PostgreSQL DSN with TLS |
| PUBLIC_URL | Exact HTTPS origin used by Twilio, without a path |
| TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN | Account that owns the number and its token |
| TWILIO_NUMBER, STAFF_NUMBER | Distinct E.164 numbers. Prevent forwarding loops |
| BUSINESS_TIMEZONE | IANA zone such as Asia/Kolkata |
| BUSINESS_INFO | Approved spoken answer, 1–400 characters |
| MODEL_MODE, OPENAI_API_KEY | openai and a server-side API project key |
| ENABLE_OUTBOUND | false by default. Only literal true enables the Calls API |
| OUTBOUND_KEY | Separate high-entropy credential of at least 24 characters if enabled |

1. Enable Voice and ConversationRelay on an eligible Twilio account, accept required terms and configure an appropriate number. Set the number's incoming Voice webhook to POST `https://your-origin/voice`. The response supplies the WSS and Connect action URLs.
2. Preserve X-Twilio-Signature and exact request paths. Allow HTTPS POST /action and WebSocket upgrades to /relay/*. Use TLS and protect proxy logs from phone numbers, relay paths and transcripts. Configure request size and connection limits.
3. Check /ready, then use approved test numbers to validate incoming speech, barge-in, signature handling, booking, disconnects and transfers. Verify region-specific disclosure, retention and consent rules before enabling outbound. This is an appointment workflow with an AI greeting, not a campaign manager.
4. Monitor active sockets, rejected signatures, turn latency, connection counts, transfer reasons and unresolved outbound jobs. Each final prompt uses a database connection and holds a call-row lock through routing. Size connection budgets across replicas and use a compatible pooler. The relay allows 8 seconds for setup, 45 seconds between frames, 10 seconds per turn and 30 normal turns. Call state expires after one hour. Each model request caps output at 400 tokens.
5. Keep staff available for model errors and unclear commit outcomes. Configure Twilio's fallback URL for API unavailability and decide how to handle unanswered staff calls. Define retention for CallSids, phone numbers, approvals and bookings. Retain deduplication keys through the retry window.
