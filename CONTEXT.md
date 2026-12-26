# Context

An agent sees only the sources named in its record (`registry/agents/*.yaml`). `src/operator_agent/context.py` builds the text for each
step, and the trace saves exactly what went in. `evidence/3-contexts.md` shows one whole context for each agent.

## What each agent sees

"Limit" is the most tokens its context may have. "Used" is what the models counted in the submitted sales week, `week2`: 204 steps with real
models, each with its context in `traces/trace.jsonl`.

| Agent | Sources | Limit | Used: middle / most | Kept out |
|---|---|---|---|---|
| Lead | Goal, rules, offer, pipeline | 9,000 | 3,775 / 4,009 | What customers wrote, word for word |
| Research | Offer, one person | 4,000 | 1,387 / 1,423 | Rules, mails, every other prospect |
| Outreach | Offer, rules, one person, their thread | 8,000 | 1,688 / 2,097 | Every other prospect, orders |
| Conversation | Offer, rules, one person, their thread | 9,000 | 2,167 / 2,540 | Every other prospect, orders |
| Pilot | Offer, rules, one person, their thread, their orders | 7,000 | 2,329 / 2,524 | Every other prospect |

"Used" also counts the instructions. The limit is checked with a rough four characters per token.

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
| Prospect | What a person said, asked for, or was promised | "timing: They want to be contacted again in March after their audit." |
| Work | What we did and what is open | "pilot order: support-pilot ordered" |
| Business | Goal, owner's changes, what the owner's team told us, free call times | "applied ev54: From today the customer-request and refund pilot costs USD 3,900" |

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

In `week2` no thread was long enough to be cut, so the sales week does not show it. Two tests do: `tests/test_memory.py` cuts a long
thread and finds the promise still in the agent's context, and the eval case from interim scenario S4 does the same for an opt-out.
An example of a saved promise is Tigist's in `memory/week-1.json`: "We promised to deliver the support-pilot in week-2 for 3500 USD."
