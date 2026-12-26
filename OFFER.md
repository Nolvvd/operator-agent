# Offer

Drawn from `registry/products/`. The agents read those records, not this page. `tests/test_docs.py` fails when a price,
a claim or a limit here differs from the records.

Prices are planning assumptions, not market rates. No business has bought either product yet.

## Customer-request and refund pilot (`support-pilot`)

- **Price:** USD 3,500
- **What it delivers:** One tested desk that answers customer requests and refunds, in two weeks
- **For whom:** small online shops and services that get many customer requests or refunds
- **Delivered by:** the Week 2 delivery harness, through its Factory contract v1 (`submit_order`, `order_status`)

| Claim we may tell | Record | Evidence in github.com/Nolvvd/agent-factory-harness |
|---|---|---|
| In its best graded run for a client it had not seen before, the desk scored 94 out of 100 and got 40 of 42 cases right. | `best-run-94` | `docs/debriefs/larkspur-run4.md` |
| In that run nothing was paid twice, across 312 checks. | `no-double-payment` | `docs/debriefs/larkspur-run4.md` |
| Refunds above the client's limit wait for a person to approve them. | `owner-approval` | `checks/planted_bugs/RESULTS.txt` |

One more claim is on record, `outdoor-shop-95`, and the gate blocks it. It was measured on older code than the version that is live.

**What it does not do:** accounting exports, route planning, medical advice.

**Known gaps:** the release gate runs a health check, not the full checks. Two trick tickets in the best run went to a person,
which was graded as wrong. How it protects customer data has not been checked.

## Customer-request report (`request-report`)

- **Price:** USD 600
- **What it delivers:** A written report on where customer requests get lost, in three days
- **For whom:** small teams that are not ready for the pilot
- **Delivered by:** the owner, by hand

No claim about results: nothing has been measured. **What it does not do:** any software or integration.
It has not been delivered to a real customer yet.
