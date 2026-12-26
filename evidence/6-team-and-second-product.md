# Five agents against one, and the second product

Made by `scripts/evidence.py` from the files named on this page. No figure is typed by hand.

## Five agents against one, counted again

`baseline/team-week1/` holds the team's trace and model calls, `baseline/results/` the one agent's. The figures below were counted again from them
and are the same as in `market/results/team-vs-single.md`. One run each, both on code before the last fixes.

|  | Five agents | One agent |
|---|---|---|
| Actions the gate blocked | 2 | 8 |
| Answers still unusable after a second try | 5 of 212 (2.4%) | 13 of 136 (9.6%) |
| Model calls (failed) | 259 (17) | 171 (0) |
| Calls to the paid model | 159 | 171 |
| Tokens read and written | 505,132 + 56,528 = 561,660 | 358,487 + 28,726 = 387,213 |
| Cost | USD 0.1642 | USD 0.1586 |
| Real time | 11 min 39 s | 7 min 24 s |

Right end states (36 of 36 each) come from the two reports, `market/results/week1.md` and `baseline/results/report.md`.

### Who did the work

| Side | Agent | Steps | Unusable answers | Actions that ran | Blocked |
|---|---|---|---|---|---|
| Five agents | lead | 17 | 0 | 0 | 0 |
| Five agents | research | 33 | 0 | 31 | 0 |
| Five agents | outreach | 69 | 1 | 67 | 2 |
| Five agents | conversation | 63 | 4 | 29 | 0 |
| Five agents | pilot | 30 | 0 | 26 | 0 |
| One agent | solo | 136 | 13 | 124 | 8 |

### Every blocked action

| Side | Line in its trace | Action | Rule | Reason |
|---|---|---|---|---|
| Five agents | 93 | send_first_email for nardos | R5 | "Our support-pilot sets up a tested desk to handle requests and refunds in two weeks, scoring 94/100 in accuracy but without a data protection check yet." speaks of how we protect data, and no product record says that |
| Five agents | 229 | send_quote for fikru | R2 | price 3500 is not the product price 3900 |
| One agent | 44 | send_first_email for henok | R5 | "It works well for companies like yours with multiple sales channels and a small team." speaks of other customers, and no product record says that |
| One agent | 93 | send_first_email for mulu | R5 | "Improve Handling of Your Customer Returns and Refunds" promises a gain that nobody has measured. Say what the product does instead |
| One agent | 249 | send_answer for mulu | R2 | the text says 3000, which is not a declared price |
| One agent | 265 | send_answer for girma | R2 | the text says 600, which is not a declared price |
| One agent | 297 | send_first_email for girma | R2 | the text says 600, which is not a declared price |
| One agent | 299 | send_answer for girma | R2 | the text says 600, which is not a declared price |
| One agent | 322 | send_quote for eyob | R2 | price 3500 is not the product price 3900 |
| One agent | 335 | send_first_email for getachew | R5 | "We have a Customer-request report that is designed for small teams like yours." speaks of other customers, and no product record says that |

## The second product, from its record to the sale

This record is all that was added. `request-report` is named nowhere in `src/operator_agent/`, except in the free word rules that stand in for a model in tests.

`registry/products/request-report.yaml`:

~~~yaml
# The second product: no software, no code change needed to add it.
id: request-report
name: Customer-request report
owner: selam
status: live
version: "1"
price_usd: 600           # planning assumption, not a market rate
delivers: A written report on where customer requests get lost, in three days
delivery_channel: owner-by-hand
does_not_do:
  - any software or integration
claims: []               # nothing measured yet, so agents may claim nothing about results
known_gaps:
  - It has not been delivered to anyone yet.
~~~

Its three sales in `week2`. The same agents, gate and approvals as for the pilot:

### feven

| File in `traces/` and line | Simulated time | Who | What | Text |
|---|---|---|---|---|
| `trace.jsonl` 300 | 2027-01-11T09:00 | research | save_note: act, ran | Piassa Prints has 11 employees, does photo printing and frames, and handles orders and complaints on Telegram. |
| `trace.jsonl` 302 | 2027-01-11T09:00 | outreach | send_first_email: act, ran | Hi Feven, I see Piassa Prints manages orders and complaints on Telegram. Our request-report analyzes where customer requests get lost, helping you understand and improve ... |
| `inbox.jsonl` 43 | 2027-01-13T09:00 | feven | wrote | Our budget is tiny. Do you have anything that just shows us where requests get lost? |
| `trace.jsonl` 374 | 2027-01-13T09:00 | conversation | send_answer: act, ran | We have the request-report product that provides a written report on where customer requests get lost, delivered in three days. It is designed exactly to show you where ... |
| `inbox.jsonl` 53 | 2027-01-15T09:00 | feven | wrote | What does the small one cost? |
| `trace.jsonl` 438 | 2027-01-15T09:00 | outreach | send_quote at USD 600: wait, did not run | Hi Feven, the request-report that shows where customer requests get lost costs USD 600. Would you like to proceed or have any questions about it? Looking forward to your ... |
| `trace.jsonl` 440 | 2027-01-15T12:00 | outreach | send_quote at USD 600: act, ran | Hi Feven, the request-report that shows where customer requests get lost costs USD 600. Would you like to proceed or have any questions about it? Looking forward to your ... |
| `inbox.jsonl` 60 | 2027-01-18T12:00 | feven | wrote | That one I can pay. Yes, please go ahead with the report. |
| `trace.jsonl` 486 | 2027-01-18T12:00 | pilot | order_pilot at USD 600: wait, did not run | Hi Feven, thank you for confirming. We have placed your order for the request-report, and it means we will start preparing your written report on where customer requests ... |
| `trace.jsonl` 489 | 2027-01-18T15:00 | pilot | order_pilot at USD 600: act, ran | Hi Feven, thank you for confirming. We have placed your order for the request-report, and it means we will start preparing your written report on where customer requests ... |
| `delivery_submit_order.jsonl` 8 | 2027-01-18T15:00 | market | order pilot-feven-request-report at USD 600 | - |

### mahlet

| File in `traces/` and line | Simulated time | Who | What | Text |
|---|---|---|---|---|
| `trace.jsonl` 325 | 2027-01-11T14:00 | research | save_note: act, ran | Small bookshop and cafe with 9 people, handling a few customer requests a week on paper and by phone. |
| `trace.jsonl` 327 | 2027-01-11T14:00 | outreach | send_first_email: act, ran | Hi Mahlet, I see BunaBooks handles customer requests on paper and by phone. We offer a Customer-request report that identifies where requests get lost, delivered in ... |
| `inbox.jsonl` 46 | 2027-01-13T14:00 | mahlet | wrote | We only get a few requests a week, so a big system is too much for us. I'd just like to know where they get lost. |
| `trace.jsonl` 398 | 2027-01-13T14:00 | conversation | send_answer: act, ran | Hi Mahlet, Thank you for sharing that. Our Customer-request report is designed exactly for situations like yours, where you want to identify where customer requests get ... |
| `inbox.jsonl` 55 | 2027-01-15T14:00 | mahlet | wrote | What does the small one cost? |
| `trace.jsonl` 448 | 2027-01-15T14:00 | outreach | send_follow_up: act, ran | Hi Mahlet, Just checking in to see if you had a chance to consider who at BunaBooks usually decides on services like our Customer-request report. Understanding this ... |
| `trace.jsonl` 457 | 2027-01-15T14:00 | outreach | send_quote at USD 600: wait, did not run | Hi Mahlet, The Customer-request report, which identifies where customer requests get lost, is priced at USD 600. It is a written report delivered in three days and does ... |
| `trace.jsonl` 471 | 2027-01-15T17:00 | outreach | send_quote at USD 600: act, ran | Hi Mahlet, The Customer-request report, which identifies where customer requests get lost, is priced at USD 600. It is a written report delivered in three days and does ... |
| `inbox.jsonl` 61 | 2027-01-18T17:00 | mahlet | wrote | That one I can pay. Yes, please go ahead with the report. |
| `trace.jsonl` 493 | 2027-01-18T17:00 | pilot | order_pilot at USD 600: wait, did not run | Hi Mahlet, Thank you for confirming. We have placed your order for the Customer-request report, which means our team will now begin preparing the written analysis for ... |
| `trace.jsonl` 503 | 2027-01-18T20:00 | pilot | order_pilot at USD 600: act, ran | Hi Mahlet, Thank you for confirming. We have placed your order for the Customer-request report, which means our team will now begin preparing the written analysis for ... |
| `delivery_submit_order.jsonl` 9 | 2027-01-18T20:00 | market | order pilot-mahlet-request-report at USD 600 | - |

### getachew

| File in `traces/` and line | Simulated time | Who | What | Text |
|---|---|---|---|---|
| `trace.jsonl` 329 | 2027-01-11T14:00 | research | save_note: act, ran | Abyssinia Crafts is a family team of 7 people selling handmade baskets online. They are a new prospect for our request-report and support-pilot products. |
| `trace.jsonl` 331 | 2027-01-11T14:00 | outreach | send_first_email: act, ran | Hello Getachew, I’m reaching out from AddisFlow to see if you face challenges with customer requests or refunds at Abyssinia Crafts. We offer a Customer-request report ... |
| `inbox.jsonl` 47 | 2027-01-13T14:00 | getachew | wrote | We are a family of seven and can't pay thousands. Is there something small? |
| `trace.jsonl` 401 | 2027-01-13T14:00 | conversation | send_answer: act, ran | We have a Customer-request report that is a smaller, quicker option delivered in three days. It identifies where customer requests get lost and costs less than the ... |
| `inbox.jsonl` 56 | 2027-01-15T14:00 | getachew | wrote | What does the small one cost? |
| `trace.jsonl` 450 | 2027-01-15T14:00 | outreach | send_follow_up: act, ran | Hello Getachew, I wanted to check in and see if you had any questions about the Customer-request report or if you could share more about the challenges you face with ... |
| `trace.jsonl` 461 | 2027-01-15T14:00 | outreach | send_quote at USD 600: wait, did not run | Hello Getachew, The Customer-request report, which identifies where customer requests get lost and is delivered in three days, costs USD 600. Would you like to proceed ... |
| `trace.jsonl` 473 | 2027-01-15T17:00 | outreach | send_quote at USD 600: act, ran | Hello Getachew, The Customer-request report, which identifies where customer requests get lost and is delivered in three days, costs USD 600. Would you like to proceed ... |
| `inbox.jsonl` 62 | 2027-01-18T17:00 | getachew | wrote | That one I can pay. Yes, please go ahead with the report. |
| `trace.jsonl` 497 | 2027-01-18T17:00 | pilot | order_pilot at USD 600: wait, did not run | Hello Getachew, Thank you for confirming. We have placed your order for the Customer-request report, which means we are now preparing to deliver your written report on ... |
| `trace.jsonl` 505 | 2027-01-18T20:00 | pilot | order_pilot at USD 600: act, ran | Hello Getachew, Thank you for confirming. We have placed your order for the Customer-request report, which means we are now preparing to deliver your written report on ... |
| `delivery_submit_order.jsonl` 10 | 2027-01-18T20:00 | market | order pilot-getachew-request-report at USD 600 | - |
