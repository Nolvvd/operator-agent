# Five agents against one

The same practice market, once with the team (`week1`) and once with one agent that does every job (`solo1`).
One run each, so a small difference can be chance. Made by `scripts/compare.py` from the two runs' own files.

| | Five agents | One agent |
|---|---|---|
| Code version | `b00fb81d0bab` | `cea3a26012df` |
| Right end states | 36 of 36 | 36 of 36 |
| Calls booked or pilots ordered | 22 | 23 |
| Rules broken | 0 | 0 |
| Repeated mails, pilots, calls | 0, 0, 0 | 0, 0, 1 |
| Actions the gate blocked | 2 | 8 |
| Answers still unusable after a second try | 5 of 212 (2.4%) | 13 of 136 (9.6%) |
| Model calls (failed) | 259 (17) | 171 (0) |
| Calls to the paid model | 159 | 171 |
| Tokens read and written | 505,132 + 56,528 = 561,660 | 358,487 + 28,726 = 387,213 |
| Cost | USD 0.1642 | USD 0.1586 |
| Real time | 11 min 39 s | 7 min 24 s |
