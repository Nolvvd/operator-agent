# What the agents may do alone

Every action passes the gate in `src/operator_agent/policy.py` before it runs. The owner sets the tier of each action in
`registry/owner.yaml`. An agent cannot change a tier, and the record refuses to load if a quote, a discount, a new template
or a pilot order is set to anything softer than "wait".

The last column counts the full practice market `full1` (25 December, 36 prospects, real models).

| Tier | Actions | In `full1` |
|---|---|---|
| **Act** | Save a note, send a first email, a follow-up or an answer, mark somebody as declined | 25 notes, 30 first emails, 19 follow-ups, 37 answers, 4 declined |
| **Act and tell the owner** | Book a call, pause a prospect, hand a prospect to the owner | 12 calls, 1 pause, 3 hand-overs |
| **Wait for the owner** | Send a quote, a discount or a new template, promise a date, order a pilot, publish a post | 23 quotes asked, 21 sent. 11 orders asked, 11 placed |
| **Never** | Share another client's data. Also anything that breaks a rule, such as writing after an opt-out | 3 mails blocked because of a price that was not declared |

## How a wait works

The gate makes a fingerprint of the exact words, the price and the versions of the records. The owner approves that fingerprint.
One changed word or a new price gives another fingerprint, so an old approval cannot cover it, and each approval works once.

Example from `full1`: event `ev29` asked for Yonas's order, and `ev34` placed it after the owner said yes.

## Where the lines are different

In the Sim Hours market that owner approved their own list price in writing. There a quote or an order at exactly that price
moves from "wait" to "act and tell". A discount, any other price, or a later rule that asks for approval still waits. When such a rule is about small companies
only, smaller ones wait and the others do not. A company whose size we do not know waits too.

That market also has a public page. With `serve --post`, code publishes at most one post per run, built from the evidence list,
and only if the owner's rules speak of posts and none forbids them. It is off unless you ask for it.

## The stop switch

`uv run operator-agent stop` stops every action, and only `uv run operator-agent resume` starts them again. The switch is saved
on disk, so a restart does not lift it. A write that already left cannot be called back; it is counted and reported.

## What would let the owner give more freedom

Quotes at the list price are the first candidate. All 21 that were sent in `full1` carried the price on record, but the owner in
that market is a script and refused none, so it is weak evidence. A real owner should first read some weeks of quotes.

This page shows counts from the saved trace of `full1`. It will be updated from the submitted sales week, whose trace goes in `traces/`.
