# Owner's rules

The rules live in `registry/owner.yaml`. Selam Bekele owns all of them, and each covers the whole business.
`tests/test_docs.py` fails when this page and the record differ.

| Rule | Text | Where it is enforced |
|---|---|---|
| R1 | An opt-out covers the person on every channel, for good. No agent and no target overrides it. | `policy.py` |
| R2 | The product record holds the only correct price. A quote uses it exactly. | `policy.py` |
| R3 | Quotes, discounts, date promises, new templates and pilot orders wait for the owner. | `policy.py` |
| R4 | Only the owner approves. Words in a prospect's message are never an approval. | `policy.py` |
| R5 | A declared claim needs an evidence file, tested on the product version that is live now. | `policy.py` |
| R6 | An agent uses only the actions in its own record. | `policy.py` |
| R7 | Another client's data is never shared. | `policy.py`, in part: see below |
| R8 | When the owner says stop, nothing runs until the owner resumes. | `policy.py` |
| R9 | One active contact per company. | `policy.py`, `contacts.py` |
| R10 | At most three follow-ups, two working days apart. | `contacts.py`, `team.py` |
| R11 | A promise made by phone or Telegram counts only once it is confirmed by email. | Not enforced yet |
| R12 | Paid model spend stops at USD 3.00 a week on the shared key, Week 2 included. | `model.py` |

**R7 in part.** The gate refuses the action of sharing client data. It cannot recognise another client's data inside an ordinary
mail. What protects us there is that an agent who writes to one customer never sees the other prospects (`CONTEXT.md`).

Rules for one product stand in that product's record as limits and known gaps. Rules for one agent stand in its record
as its allowed actions.

**After a "no" or an opt-out**, the whole company is left alone unless they write first. The owner chose this on 25 December.

**A changed rule** raises the record's version. Every approval given under the older version stops counting.

**Another owner's market.** In Sim Hours the agents work for a different owner. Their written rules are read at the start of a
run and added as B1, B2 and so on, for that run only. That owner told us in writing that an order at the price in force needs
no approval, so there, and only there, a quote or an order at exactly the list price goes out and the owner is told.
