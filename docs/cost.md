# Cost assumptions

Illustrative US pricing from page 2 of the supplied workflow PDF. Confirm current country, plan, usage tiers and billing increments before budgeting.

| Item | Assumption |
|---|---:|
| [Twilio ConversationRelay](https://www.twilio.com/en-us/voice/pricing/us) | $0.07/min |
| US local inbound / outbound voice | $0.0085 / $0.014 per minute |
| US local number | $1.15/month |
| [OpenAI GPT-5.4 mini](https://openai.com/api/pricing/) | $0.75 input and $4.50 output per million tokens |
| Supabase Pro, shared | From $25/month |
| Render compute | From $7/month |

Monthly cost in USD ≈ relay minutes × 0.07 + inbound minutes × 0.0085 + outbound minutes × 0.014 + numbers × 1.15 + (input tokens × 0.75 + output tokens × 4.50) / 1,000,000 + hosting.

For 1,000 inbound relay minutes, one number, 2 million input tokens and 200,000 output tokens, the estimate is $82.05 before hosting, or $114.05 with the sample database and compute costs. Staff transfer legs, taxes, network, monitoring and workspace fees are extra. Measure token counts and actual connected minutes in staging.
