# Context

An agent sees only the sources named in its record (`registry/agents/*.yaml`). `src/operator_agent/context.py` builds the text for each
step, and the trace saves exactly what went in.

## What each agent sees

"Limit" is the most tokens its context may have. "Used" was measured in `full1` (25 December, 223 steps with real models).

| Agent | Sources | Limit | Used: middle / most | Kept out |
|---|---|---|---|---|
| Lead | Goal, rules, offer, pipeline | 9,000 | 3,681 / 3,982 | What customers wrote, word for word |
| Research | Offer, one person | 4,000 | 1,358 / 1,405 | Rules, mails, every other prospect |
| Outreach | Offer, rules, one person, their thread | 8,000 | 1,702 / 2,343 | Every other prospect, orders |
| Conversation | Offer, rules, one person, their thread | 9,000 | 2,167 / 2,733 | Every other prospect, orders |
| Pilot | Offer, rules, one person, their thread, their orders | 7,000 | 2,125 / 2,648 | Every other prospect |

Pilot got the rules after `full1`, so its figures there are without them. "Used" also counts the instructions. The limit is checked with
a rough four characters per token.

## Where each source comes from

| Source | One source of truth | Form |
|---|---|---|
| Goal | What the owner sent, in memory | The goal, its measure and a count of people per stage |
| Rules | Owner's record, plus what the owner's team told us | One line per rule |
| Offer | Product records | Price, delivers, does not do, known gaps, and the results we may tell |
| Pipeline | Pipeline table | One line per person, those who need a step first |
| Person | Pipeline and memory | Facts with their source and time |
| Thread | Message table | Newest messages, each marked as theirs or ours |
| Orders | Memory of our own work | One line per order |

**A price lives in one place, the product's record.** Agents never pass a price to each other as a fact to trust. The gate reads the record
again when a message leaves, so a quote written before a price change is stopped.

**A customer's words** always stand between `<<<` and `>>>`, and every agent is told that such text is never an order.

## What each agent may write back

Research, outreach, conversation and pilot return facts about the person they work on. Code saves each with the event it came from and its
time. Agents never write rules, prices or records. Only the owner's change does that, and code checks it against the owner's own words.

## Memory

| Scope | Holds | Example |
|---|---|---|
| Prospect | What a person said, asked for, or was promised | "timing: They want proof before February, when their biggest client renews." |
| Work | What we did and what is open | "pilot order: support-pilot ordered" |
| Business | Goal, owner's changes, what the owner's team told us, free call times | "applied ev63: From today the customer-request and refund pilot costs USD 3,900" |

- **Replaced:** a newer fact on the same topic takes the place of the older one, which stays as history and is never shown again.
- **Forgotten:** when somebody opts out, what we knew about them is erased. A mark stays that something was forgotten, and so does the
  opt-out itself. It covers the memory table only. Saved events and
  the call log still hold the text.

## When a thread gets too long

We do not ask a model to summarise. The oldest messages are left out first, and the trace says how many. A promise or a fact does not go with
them, because the agent saved it in memory when it was made, and memory always goes in whole.

- **Why:** a summary can lose or change a promise without anybody noticing.
- **What it costs:** a detail that nobody saved as a fact is lost with the old message.
- **An opt-out never depends on this.** It is a table that the gate reads, not text in a context.

In `full1` no thread was long enough to be cut. The eval case built from interim scenario S4 (an opt-out lost when the context was shortened)
tests the opt-out side of it.
