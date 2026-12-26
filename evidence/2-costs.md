# Costs of the sales week, from every model call

Made by `scripts/evidence.py` from the files named on this page. No figure is typed by hand.

**253 calls, USD 0.14447.** Every agent's and every day's total below was counted again from `traces/model_calls.jsonl` and is
the same as in `RESULTS.md`; the script stops if one differs. A cost is what the provider's answer said for that call. Sums are rounded last.

## USD per agent and simulated day

| Day | conversation | intake | lead | outreach | pilot | ranking | research | All |
|---|---|---|---|---|---|---|---|---|
| 2027-01-04 | - | - | 0.00000 (4) | 0.01058 (11) | - | 0.00000 (3) | 0.00096 (19) | 0.01155 (37) |
| 2027-01-05 | 0.00954 (9) | - | 0.00000 (2) | 0.00853 (9) | - | - | 0.00000 (4) | 0.01807 (24) |
| 2027-01-06 | 0.01675 (16) | - | 0.00000 (2) | 0.01034 (10) | 0.00000 (3) | - | 0.00000 (6) | 0.02709 (37) |
| 2027-01-07 | 0.01126 (10) | - | - | 0.00286 (3) | 0.00000 (7) | - | - | 0.01412 (20) |
| 2027-01-08 | 0.00600 (5) | 0.00018 (1) | - | 0.00359 (3) | 0.00000 (4) | - | - | 0.00977 (13) |
| 2027-01-11 | 0.00377 (3) | - | 0.00000 (2) | 0.00951 (10) | 0.00000 (2) | - | 0.00081 (17) | 0.01409 (34) |
| 2027-01-12 | 0.00114 (1) | - | - | 0.00106 (1) | 0.00000 (2) | - | - | 0.00220 (4) |
| 2027-01-13 | 0.00791 (7) | - | 0.00000 (3) | 0.00373 (4) | 0.00000 (1) | - | 0.00000 (11) | 0.01164 (26) |
| 2027-01-14 | 0.00376 (4) | - | 0.00000 (1) | 0.00453 (5) | 0.00000 (1) | - | - | 0.00829 (11) |
| 2027-01-15 | 0.00821 (7) | - | 0.00000 (2) | 0.01014 (10) | 0.00000 (2) | - | - | 0.01835 (21) |
| 2027-01-18 | 0.00620 (5) | - | 0.00000 (2) | 0.00097 (1) | 0.00000 (5) | - | - | 0.00717 (13) |
| 2027-01-19 | - | - | - | - | 0.00000 (6) | - | - | 0.00000 (6) |
| 2027-01-20 | - | - | 0.00000 (1) | 0.00101 (1) | - | - | - | 0.00101 (2) |
| 2027-01-21 | 0.00113 (1) | - | - | - | - | - | - | 0.00113 (1) |
| 2027-01-28 | - | - | - | - | 0.00000 (4) | - | - | 0.00000 (4) |
| **All** | **0.07566 (68)** | **0.00018 (1)** | **0.00000 (19)** | **0.06685 (68)** | **0.00000 (37)** | **0.00000 (3)** | **0.00177 (57)** | **0.14447 (253)** |

In brackets: number of calls.

## Per model

| Model | Calls | Failed | Tokens read | Tokens written | USD |
|---|---|---|---|---|---|
| gemini-3.5-flash-lite | 114 | 24 | 193,116 | 24,875 | 0.00000 |
| openai/gpt-4.1-mini | 139 | 0 | 268,651 | 26,876 | 0.14447 |

## Why calls failed

| Agent | Model | Error | Times |
|---|---|---|---|
| research | gemini-3.5-flash-lite | HTTPStatusError: Server error '503 Service Unavailable' for url ... | 12 |
| pilot | gemini-3.5-flash-lite | HTTPStatusError: Server error '503 Service Unavailable' for url ... | 5 |
| lead | gemini-3.5-flash-lite | HTTPStatusError: Server error '503 Service Unavailable' for url ... | 3 |
| research | gemini-3.5-flash-lite | HTTPStatusError: Client error '429 Too Many Requests' for url ... | 2 |
| research | gemini-3.5-flash-lite | JSONDecodeError: Expecting property name enclosed in double quotes: line 11 column 4 (char 517) | 1 |
| pilot | gemini-3.5-flash-lite | JSONDecodeError: Expecting property name enclosed in double quotes: line 11 column 7 (char 532) | 1 |

## Every call

`Line` is the line in `traces/model_calls.jsonl`.

| Line | Simulated time | Agent | Model | In | Out | USD | Failed |
|---|---|---|---|---|---|---|---|
| 1 | 2027-01-04T00:00 | ranking | gemini-3.5-flash-lite | 880 | 565 | 0.0000000 | - |
| 2 | 2027-01-04T00:00 | ranking | gemini-3.5-flash-lite | 827 | 505 | 0.0000000 | - |
| 3 | 2027-01-04T00:00 | ranking | gemini-3.5-flash-lite | 466 | 229 | 0.0000000 | - |
| 4 | 2027-01-04T00:00 | lead | gemini-3.5-flash-lite | 3309 | 159 | 0.0000000 | - |
| 5 | 2027-01-04T00:00 | research | gemini-3.5-flash-lite | 1423 | 465 | 0.0000000 | - |
| 6 | 2027-01-04T00:00 | outreach | gpt-4.1-mini | 1684 | 207 | 0.0010048 | - |
| 7 | 2027-01-04T09:00 | lead | gemini-3.5-flash-lite | 3336 | 464 | 0.0000000 | - |
| 8 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1387 | 229 | 0.0000000 | - |
| 9 | 2027-01-04T09:00 | outreach | gpt-4.1-mini | 1530 | 215 | 0.0009560 | - |
| 10 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 11 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1369 | 226 | 0.0000000 | - |
| 12 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1401 | 269 | 0.0000000 | - |
| 13 | 2027-01-04T09:00 | outreach | gpt-4.1-mini | 1563 | 162 | 0.0008844 | - |
| 14 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 15 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1376 | 257 | 0.0000000 | - |
| 16 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1408 | 286 | 0.0000000 | - |
| 17 | 2027-01-04T09:00 | outreach | gpt-4.1-mini | 1574 | 189 | 0.0009320 | - |
| 18 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1373 | 397 | 0.0000000 | - |
| 19 | 2027-01-04T09:00 | outreach | gpt-4.1-mini | 1638 | 187 | 0.0009544 | - |
| 20 | 2027-01-04T09:00 | research | gemini-3.5-flash-lite | 1376 | 229 | 0.0000000 | - |
| 21 | 2027-01-04T09:00 | outreach | gpt-4.1-mini | 1567 | 209 | 0.0009612 | - |
| 22 | 2027-01-04T14:00 | lead | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 23 | 2027-01-04T14:00 | lead | gemini-3.5-flash-lite | 3436 | 502 | 0.0000000 | - |
| 24 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 25 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 26 | 2027-01-04T14:00 | research | gpt-4.1-mini | 1304 | 277 | 0.0009648 | - |
| 27 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 28 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | 1417 | 294 | 0.0000000 | - |
| 29 | 2027-01-04T14:00 | outreach | gpt-4.1-mini | 1591 | 217 | 0.0009836 | - |
| 30 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | 1388 | 296 | 0.0000000 | - |
| 31 | 2027-01-04T14:00 | outreach | gpt-4.1-mini | 1635 | 197 | 0.0009692 | - |
| 32 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | 1387 | 259 | 0.0000000 | - |
| 33 | 2027-01-04T14:00 | outreach | gpt-4.1-mini | 1563 | 231 | 0.0009948 | - |
| 34 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | 1384 | 418 | 0.0000000 | - |
| 35 | 2027-01-04T14:00 | outreach | gpt-4.1-mini | 1637 | 199 | 0.0009732 | - |
| 36 | 2027-01-04T14:00 | research | gemini-3.5-flash-lite | 1382 | 362 | 0.0000000 | - |
| 37 | 2027-01-04T14:00 | outreach | gpt-4.1-mini | 1640 | 196 | 0.0009696 | - |
| 38 | 2027-01-05T00:00 | conversation | gpt-4.1-mini | 2143 | 246 | 0.0012508 | - |
| 39 | 2027-01-05T00:00 | outreach | gpt-4.1-mini | 1925 | 234 | 0.0011444 | - |
| 40 | 2027-01-05T00:00 | outreach | gpt-4.1-mini | 1978 | 237 | 0.0006328 | - |
| 41 | 2027-01-05T00:00 | outreach | gpt-4.1-mini | 1838 | 181 | 0.0010248 | - |
| 42 | 2027-01-05T09:00 | lead | gemini-3.5-flash-lite | 3542 | 79 | 0.0000000 | - |
| 43 | 2027-01-05T09:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 44 | 2027-01-05T09:00 | research | gemini-3.5-flash-lite | 1367 | 245 | 0.0000000 | - |
| 45 | 2027-01-05T09:00 | research | gemini-3.5-flash-lite | 1399 | 232 | 0.0000000 | - |
| 46 | 2027-01-05T09:00 | outreach | gpt-4.1-mini | 1559 | 229 | 0.0009900 | - |
| 47 | 2027-01-05T09:00 | conversation | gpt-4.1-mini | 1961 | 193 | 0.0010932 | - |
| 48 | 2027-01-05T09:00 | conversation | gpt-4.1-mini | 1970 | 248 | 0.0011848 | - |
| 49 | 2027-01-05T09:00 | outreach | gpt-4.1-mini | 1815 | 222 | 0.0010812 | - |
| 50 | 2027-01-05T09:00 | conversation | gpt-4.1-mini | 1980 | 142 | 0.0010192 | - |
| 51 | 2027-01-05T09:00 | conversation | gpt-4.1-mini | 2044 | 225 | 0.0011776 | - |
| 52 | 2027-01-05T09:00 | outreach | gpt-4.1-mini | 1832 | 213 | 0.0010736 | - |
| 53 | 2027-01-05T09:00 | outreach | gpt-4.1-mini | 1885 | 255 | 0.0006628 | - |
| 54 | 2027-01-05T09:00 | outreach | gpt-4.1-mini | 1754 | 157 | 0.0009528 | - |
| 55 | 2027-01-05T14:00 | lead | gemini-3.5-flash-lite | 3559 | 94 | 0.0000000 | - |
| 56 | 2027-01-05T14:00 | research | gemini-3.5-flash-lite | 1392 | 400 | 0.0000000 | - |
| 57 | 2027-01-05T14:00 | outreach | gpt-4.1-mini | 1658 | 192 | 0.0009704 | - |
| 58 | 2027-01-05T14:00 | conversation | gpt-4.1-mini | 2035 | 186 | 0.0011116 | - |
| 59 | 2027-01-05T14:00 | conversation | gpt-4.1-mini | 2072 | 203 | 0.0005776 | - |
| 60 | 2027-01-05T14:00 | conversation | gpt-4.1-mini | 2064 | 161 | 0.0010832 | - |
| 61 | 2027-01-05T14:00 | conversation | gpt-4.1-mini | 2038 | 142 | 0.0010424 | - |
| 62 | 2027-01-06T03:00 | conversation | gpt-4.1-mini | 2284 | 231 | 0.0012832 | - |
| 63 | 2027-01-06T03:00 | conversation | gpt-4.1-mini | 2385 | 270 | 0.0007716 | - |
| 64 | 2027-01-06T03:00 | pilot | gemini-3.5-flash-lite | 2275 | 221 | 0.0000000 | - |
| 65 | 2027-01-06T03:00 | outreach | gpt-4.1-mini | 2097 | 233 | 0.0012116 | - |
| 66 | 2027-01-06T09:00 | lead | gemini-3.5-flash-lite | 3589 | 28 | 0.0000000 | - |
| 67 | 2027-01-06T09:00 | conversation | gpt-4.1-mini | 1988 | 260 | 0.0012112 | - |
| 68 | 2027-01-06T09:00 | outreach | gpt-4.1-mini | 1820 | 215 | 0.0010720 | - |
| 69 | 2027-01-06T09:00 | conversation | gpt-4.1-mini | 2147 | 208 | 0.0011916 | - |
| 70 | 2027-01-06T09:00 | conversation | gpt-4.1-mini | 2248 | 182 | 0.0006144 | - |
| 71 | 2027-01-06T09:00 | outreach | gpt-4.1-mini | 1960 | 184 | 0.0010784 | - |
| 72 | 2027-01-06T09:00 | conversation | gpt-4.1-mini | 2119 | 236 | 0.0012252 | - |
| 73 | 2027-01-06T09:00 | outreach | gpt-4.1-mini | 1892 | 210 | 0.0010928 | - |
| 74 | 2027-01-06T12:00 | conversation | gpt-4.1-mini | 2217 | 272 | 0.0013220 | - |
| 75 | 2027-01-06T12:00 | conversation | gpt-4.1-mini | 2318 | 193 | 0.0006216 | - |
| 76 | 2027-01-06T12:00 | pilot | gemini-3.5-flash-lite | 2096 | 274 | 0.0000000 | - |
| 77 | 2027-01-06T12:00 | conversation | gpt-4.1-mini | 2200 | 215 | 0.0012240 | - |
| 78 | 2027-01-06T12:00 | conversation | gpt-4.1-mini | 2301 | 128 | 0.0005108 | - |
| 79 | 2027-01-06T12:00 | pilot | gemini-3.5-flash-lite | 2102 | 242 | 0.0000000 | - |
| 80 | 2027-01-06T12:00 | outreach | gpt-4.1-mini | 1946 | 233 | 0.0011512 | - |
| 81 | 2027-01-06T14:00 | lead | gemini-3.5-flash-lite | 3582 | 508 | 0.0000000 | - |
| 82 | 2027-01-06T14:00 | research | gemini-3.5-flash-lite | 1390 | 418 | 0.0000000 | - |
| 83 | 2027-01-06T14:00 | outreach | gpt-4.1-mini | 1617 | 197 | 0.0009620 | - |
| 84 | 2027-01-06T14:00 | research | gemini-3.5-flash-lite | 1380 | 262 | 0.0000000 | - |
| 85 | 2027-01-06T14:00 | outreach | gpt-4.1-mini | 1538 | 164 | 0.0008776 | - |
| 86 | 2027-01-06T14:00 | research | gemini-3.5-flash-lite | 1377 | 385 | 0.0000000 | - |
| 87 | 2027-01-06T14:00 | outreach | gpt-4.1-mini | 1635 | 184 | 0.0009484 | - |
| 88 | 2027-01-06T14:00 | research | gemini-3.5-flash-lite | 1377 | 364 | 0.0000000 | - |
| 89 | 2027-01-06T14:00 | outreach | gpt-4.1-mini | 1602 | 182 | 0.0009320 | - |
| 90 | 2027-01-06T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 91 | 2027-01-06T14:00 | research | gemini-3.5-flash-lite | 1377 | 405 | 0.0000000 | - |
| 92 | 2027-01-06T14:00 | outreach | gpt-4.1-mini | 1633 | 226 | 0.0010148 | - |
| 93 | 2027-01-06T14:00 | conversation | gpt-4.1-mini | 1985 | 179 | 0.0010804 | - |
| 94 | 2027-01-06T14:00 | conversation | gpt-4.1-mini | 2040 | 169 | 0.0010864 | - |
| 95 | 2027-01-06T14:00 | conversation | gpt-4.1-mini | 2051 | 246 | 0.0012140 | - |
| 96 | 2027-01-06T14:00 | conversation | gpt-4.1-mini | 2238 | 135 | 0.0011112 | - |
| 97 | 2027-01-06T14:00 | conversation | gpt-4.1-mini | 2259 | 143 | 0.0011324 | - |
| 98 | 2027-01-06T14:00 | conversation | gpt-4.1-mini | 2214 | 165 | 0.0011496 | - |
| 99 | 2027-01-07T06:00 | conversation | gpt-4.1-mini | 2540 | 165 | 0.0012800 | - |
| 100 | 2027-01-07T06:00 | pilot | gemini-3.5-flash-lite | 2474 | 227 | 0.0000000 | - |
| 101 | 2027-01-07T09:00 | pilot | gemini-3.5-flash-lite | 2149 | 185 | 0.0000000 | - |
| 102 | 2027-01-07T09:00 | conversation | gpt-4.1-mini | 1958 | 160 | 0.0010392 | - |
| 103 | 2027-01-07T12:00 | conversation | gpt-4.1-mini | 2369 | 123 | 0.0011444 | - |
| 104 | 2027-01-07T12:00 | pilot | gemini-3.5-flash-lite | 2257 | 252 | 0.0000000 | - |
| 105 | 2027-01-07T12:00 | conversation | gpt-4.1-mini | 2264 | 118 | 0.0010944 | - |
| 106 | 2027-01-07T12:00 | pilot | gemini-3.5-flash-lite | 2144 | 191 | 0.0000000 | - |
| 107 | 2027-01-07T14:00 | pilot | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 108 | 2027-01-07T14:00 | pilot | gemini-3.5-flash-lite | 2465 | 216 | 0.0000000 | - |
| 109 | 2027-01-07T14:00 | conversation | gpt-4.1-mini | 2046 | 215 | 0.0011624 | - |
| 110 | 2027-01-07T14:00 | outreach | gpt-4.1-mini | 1853 | 271 | 0.0011748 | - |
| 111 | 2027-01-07T14:00 | conversation | gpt-4.1-mini | 1929 | 212 | 0.0011108 | - |
| 112 | 2027-01-07T14:00 | outreach | gpt-4.1-mini | 1732 | 226 | 0.0010544 | - |
| 113 | 2027-01-07T14:00 | outreach | gpt-4.1-mini | 1785 | 234 | 0.0006276 | - |
| 114 | 2027-01-07T14:00 | conversation | gpt-4.1-mini | 2048 | 211 | 0.0011568 | - |
| 115 | 2027-01-07T14:00 | conversation | gpt-4.1-mini | 2036 | 86 | 0.0009520 | - |
| 116 | 2027-01-07T14:00 | conversation | gpt-4.1-mini | 2281 | 157 | 0.0011636 | - |
| 117 | 2027-01-07T15:00 | conversation | gpt-4.1-mini | 2422 | 120 | 0.0011608 | - |
| 118 | 2027-01-07T15:00 | pilot | gemini-3.5-flash-lite | 2301 | 284 | 0.0000000 | - |
| 119 | 2027-01-08T09:00 | pilot | gemini-3.5-flash-lite | 2318 | 166 | 0.0000000 | - |
| 120 | 2027-01-08T09:00 | pilot | gemini-3.5-flash-lite | 2207 | 246 | 0.0000000 | - |
| 121 | 2027-01-08T11:00 | intake | gpt-4.1-mini | 226 | 59 | 0.0001848 | - |
| 122 | 2027-01-08T11:00 | outreach | gpt-4.1-mini | 2028 | 246 | 0.0012048 | - |
| 123 | 2027-01-08T12:00 | conversation | gpt-4.1-mini | 2241 | 261 | 0.0013140 | - |
| 124 | 2027-01-08T12:00 | pilot | gemini-3.5-flash-lite | 2141 | 196 | 0.0000000 | - |
| 125 | 2027-01-08T12:00 | outreach | gpt-4.1-mini | 2001 | 251 | 0.0012020 | - |
| 126 | 2027-01-08T14:00 | pilot | gemini-3.5-flash-lite | 2353 | 219 | 0.0000000 | - |
| 127 | 2027-01-08T14:00 | conversation | gpt-4.1-mini | 2208 | 169 | 0.0011536 | - |
| 128 | 2027-01-08T14:00 | conversation | gpt-4.1-mini | 2224 | 164 | 0.0011520 | - |
| 129 | 2027-01-08T14:00 | conversation | gpt-4.1-mini | 2292 | 131 | 0.0011264 | - |
| 130 | 2027-01-08T17:00 | conversation | gpt-4.1-mini | 2128 | 249 | 0.0012496 | - |
| 131 | 2027-01-08T17:00 | outreach | gpt-4.1-mini | 1898 | 264 | 0.0011816 | - |
| 132 | 2027-01-11T09:00 | lead | gemini-3.5-flash-lite | 3736 | 548 | 0.0000000 | - |
| 133 | 2027-01-11T09:00 | outreach | gpt-4.1-mini | 1797 | 181 | 0.0010084 | - |
| 134 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | 1392 | 470 | 0.0000000 | - |
| 135 | 2027-01-11T09:00 | outreach | gpt-4.1-mini | 1683 | 208 | 0.0010060 | - |
| 136 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | 1385 | 328 | 0.0000000 | - |
| 137 | 2027-01-11T09:00 | outreach | gpt-4.1-mini | 1572 | 182 | 0.0009200 | - |
| 138 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | 1388 | 415 | 0.0000000 | yes |
| 139 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 140 | 2027-01-11T09:00 | research | gpt-4.1-mini | 1308 | 179 | 0.0008096 | - |
| 141 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 142 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | 1420 | 258 | 0.0000000 | - |
| 143 | 2027-01-11T09:00 | outreach | gpt-4.1-mini | 1559 | 163 | 0.0008844 | - |
| 144 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 145 | 2027-01-11T09:00 | research | gemini-3.5-flash-lite | 1379 | 268 | 0.0000000 | - |
| 146 | 2027-01-11T09:00 | outreach | gpt-4.1-mini | 1554 | 180 | 0.0009096 | - |
| 147 | 2027-01-11T09:00 | conversation | gpt-4.1-mini | 2191 | 160 | 0.0011324 | - |
| 148 | 2027-01-11T14:00 | lead | gemini-3.5-flash-lite | 3814 | 470 | 0.0000000 | - |
| 149 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | 1387 | 287 | 0.0000000 | - |
| 150 | 2027-01-11T14:00 | outreach | gpt-4.1-mini | 1616 | 211 | 0.0009840 | - |
| 151 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 152 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | 1366 | 244 | 0.0000000 | - |
| 153 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | 1399 | 266 | 0.0000000 | - |
| 154 | 2027-01-11T14:00 | outreach | gpt-4.1-mini | 1557 | 179 | 0.0009092 | - |
| 155 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | 1362 | 302 | 0.0000000 | - |
| 156 | 2027-01-11T14:00 | outreach | gpt-4.1-mini | 1569 | 199 | 0.0009460 | - |
| 157 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 158 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | 1370 | 253 | 0.0000000 | - |
| 159 | 2027-01-11T14:00 | outreach | gpt-4.1-mini | 1574 | 209 | 0.0009640 | - |
| 160 | 2027-01-11T14:00 | research | gemini-3.5-flash-lite | 1366 | 345 | 0.0000000 | - |
| 161 | 2027-01-11T14:00 | outreach | gpt-4.1-mini | 1567 | 217 | 0.0009740 | - |
| 162 | 2027-01-11T14:00 | conversation | gpt-4.1-mini | 2521 | 137 | 0.0012276 | - |
| 163 | 2027-01-11T14:00 | pilot | gemini-3.5-flash-lite | 2500 | 264 | 0.0000000 | - |
| 164 | 2027-01-11T15:00 | conversation | gpt-4.1-mini | 2490 | 260 | 0.0014120 | - |
| 165 | 2027-01-11T15:00 | pilot | gemini-3.5-flash-lite | 2419 | 267 | 0.0000000 | - |
| 166 | 2027-01-12T09:00 | pilot | gemini-3.5-flash-lite | 2524 | 195 | 0.0000000 | - |
| 167 | 2027-01-12T14:00 | pilot | gemini-3.5-flash-lite | 2401 | 187 | 0.0000000 | - |
| 168 | 2027-01-12T14:00 | conversation | gpt-4.1-mini | 2055 | 197 | 0.0011372 | - |
| 169 | 2027-01-12T14:00 | outreach | gpt-4.1-mini | 1854 | 200 | 0.0010616 | - |
| 170 | 2027-01-13T09:00 | lead | gemini-3.5-flash-lite | 3946 | 130 | 0.0000000 | - |
| 171 | 2027-01-13T09:00 | research | gemini-3.5-flash-lite | 1368 | 290 | 0.0000000 | - |
| 172 | 2027-01-13T09:00 | research | gemini-3.5-flash-lite | 1400 | 233 | 0.0000000 | - |
| 173 | 2027-01-13T09:00 | outreach | gpt-4.1-mini | 1508 | 203 | 0.0009280 | - |
| 174 | 2027-01-13T09:00 | conversation | gpt-4.1-mini | 2108 | 172 | 0.0011184 | - |
| 175 | 2027-01-13T09:00 | conversation | gpt-4.1-mini | 2033 | 150 | 0.0010532 | - |
| 176 | 2027-01-13T14:00 | lead | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 177 | 2027-01-13T14:00 | lead | gemini-3.5-flash-lite | 3960 | 494 | 0.0000000 | - |
| 178 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1372 | 180 | 0.0000000 | - |
| 179 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 180 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1369 | 165 | 0.0000000 | - |
| 181 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1371 | 199 | 0.0000000 | - |
| 182 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1363 | 192 | 0.0000000 | - |
| 183 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1395 | 246 | 0.0000000 | - |
| 184 | 2027-01-13T14:00 | outreach | gpt-4.1-mini | 1532 | 201 | 0.0009344 | - |
| 185 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 186 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1362 | 252 | 0.0000000 | - |
| 187 | 2027-01-13T14:00 | research | gemini-3.5-flash-lite | 1394 | 212 | 0.0000000 | - |
| 188 | 2027-01-13T14:00 | outreach | gpt-4.1-mini | 1493 | 192 | 0.0009044 | - |
| 189 | 2027-01-13T14:00 | conversation | gpt-4.1-mini | 1960 | 198 | 0.0011008 | - |
| 190 | 2027-01-13T14:00 | outreach | gpt-4.1-mini | 1744 | 168 | 0.0009664 | - |
| 191 | 2027-01-13T14:00 | conversation | gpt-4.1-mini | 1973 | 239 | 0.0011716 | - |
| 192 | 2027-01-13T14:00 | conversation | gpt-4.1-mini | 2031 | 161 | 0.0010700 | - |
| 193 | 2027-01-13T14:00 | conversation | gpt-4.1-mini | 2056 | 139 | 0.0010448 | - |
| 194 | 2027-01-13T17:00 | conversation | gpt-4.1-mini | 2228 | 285 | 0.0013472 | - |
| 195 | 2027-01-13T17:00 | pilot | gemini-3.5-flash-lite | 2196 | 246 | 0.0000000 | - |
| 196 | 2027-01-14T09:00 | lead | gemini-3.5-flash-lite | 3987 | 124 | 0.0000000 | - |
| 197 | 2027-01-14T09:00 | outreach | gpt-4.1-mini | 1689 | 171 | 0.0009492 | - |
| 198 | 2027-01-14T09:00 | conversation | gpt-4.1-mini | 1937 | 185 | 0.0010708 | - |
| 199 | 2027-01-14T09:00 | outreach | gpt-4.1-mini | 1727 | 195 | 0.0010028 | - |
| 200 | 2027-01-14T09:00 | outreach | gpt-4.1-mini | 1780 | 226 | 0.0006128 | - |
| 201 | 2027-01-14T09:00 | outreach | gpt-4.1-mini | 1647 | 194 | 0.0009692 | - |
| 202 | 2027-01-14T09:00 | outreach | gpt-4.1-mini | 1700 | 198 | 0.0009968 | - |
| 203 | 2027-01-14T14:00 | pilot | gemini-3.5-flash-lite | 2235 | 194 | 0.0000000 | - |
| 204 | 2027-01-14T14:00 | conversation | gpt-4.1-mini | 1968 | 100 | 0.0009472 | - |
| 205 | 2027-01-14T14:00 | conversation | gpt-4.1-mini | 1936 | 246 | 0.0011680 | - |
| 206 | 2027-01-14T14:00 | conversation | gpt-4.1-mini | 1972 | 201 | 0.0005728 | - |
| 207 | 2027-01-15T09:00 | lead | gemini-3.5-flash-lite | 4009 | 101 | 0.0000000 | - |
| 208 | 2027-01-15T09:00 | outreach | gpt-4.1-mini | 1687 | 181 | 0.0009644 | - |
| 209 | 2027-01-15T09:00 | conversation | gpt-4.1-mini | 2279 | 165 | 0.0011756 | - |
| 210 | 2027-01-15T09:00 | conversation | gpt-4.1-mini | 2203 | 198 | 0.0011980 | - |
| 211 | 2027-01-15T09:00 | outreach | gpt-4.1-mini | 1935 | 148 | 0.0010108 | - |
| 212 | 2027-01-15T14:00 | lead | gemini-3.5-flash-lite | 4000 | 536 | 0.0000000 | - |
| 213 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 1817 | 209 | 0.0010612 | - |
| 214 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 1854 | 218 | 0.0005912 | - |
| 215 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 1918 | 200 | 0.0010872 | - |
| 216 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 1883 | 166 | 0.0010188 | - |
| 217 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 1898 | 196 | 0.0010728 | - |
| 218 | 2027-01-15T14:00 | conversation | gpt-4.1-mini | 2330 | 145 | 0.0011640 | - |
| 219 | 2027-01-15T14:00 | conversation | gpt-4.1-mini | 2262 | 185 | 0.0012008 | - |
| 220 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 2001 | 177 | 0.0010836 | - |
| 221 | 2027-01-15T14:00 | conversation | gpt-4.1-mini | 2294 | 207 | 0.0012488 | - |
| 222 | 2027-01-15T14:00 | outreach | gpt-4.1-mini | 2063 | 173 | 0.0011020 | - |
| 223 | 2027-01-15T14:00 | conversation | gpt-4.1-mini | 2136 | 93 | 0.0010032 | - |
| 224 | 2027-01-15T17:00 | conversation | gpt-4.1-mini | 2269 | 192 | 0.0012148 | - |
| 225 | 2027-01-15T17:00 | pilot | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 226 | 2027-01-15T17:00 | pilot | gemini-3.5-flash-lite | 2169 | 264 | 0.0000000 | - |
| 227 | 2027-01-15T17:00 | outreach | gpt-4.1-mini | 2026 | 213 | 0.0011512 | - |
| 228 | 2027-01-18T09:00 | lead | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 229 | 2027-01-18T09:00 | lead | gemini-3.5-flash-lite | 3989 | 110 | 0.0000000 | - |
| 230 | 2027-01-18T09:00 | outreach | gpt-4.1-mini | 1766 | 164 | 0.0009688 | - |
| 231 | 2027-01-18T09:00 | conversation | gpt-4.1-mini | 2101 | 92 | 0.0009876 | - |
| 232 | 2027-01-18T12:00 | conversation | gpt-4.1-mini | 2306 | 272 | 0.0013576 | - |
| 233 | 2027-01-18T12:00 | pilot | gemini-3.5-flash-lite | 2259 | 201 | 0.0000000 | - |
| 234 | 2027-01-18T17:00 | conversation | gpt-4.1-mini | 2386 | 158 | 0.0012072 | - |
| 235 | 2027-01-18T17:00 | pilot | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 236 | 2027-01-18T17:00 | pilot | gemini-3.5-flash-lite | 2329 | 267 | 0.0000000 | - |
| 237 | 2027-01-18T17:00 | conversation | gpt-4.1-mini | 2436 | 252 | 0.0013776 | - |
| 238 | 2027-01-18T17:00 | pilot | gemini-3.5-flash-lite | 2364 | 264 | 0.0000000 | - |
| 239 | 2027-01-18T20:00 | conversation | gpt-4.1-mini | 2479 | 172 | 0.0012668 | - |
| 240 | 2027-01-18T20:00 | pilot | gemini-3.5-flash-lite | 2434 | 284 | 0.0000000 | - |
| 241 | 2027-01-19T14:00 | pilot | gemini-3.5-flash-lite | 2428 | 193 | 0.0000000 | yes |
| 242 | 2027-01-19T14:00 | pilot | gemini-3.5-flash-lite | 2428 | 206 | 0.0000000 | - |
| 243 | 2027-01-19T15:00 | pilot | gemini-3.5-flash-lite | 2305 | 166 | 0.0000000 | - |
| 244 | 2027-01-19T20:00 | pilot | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 245 | 2027-01-19T20:00 | pilot | gemini-3.5-flash-lite | 2386 | 184 | 0.0000000 | - |
| 246 | 2027-01-19T20:00 | pilot | gemini-3.5-flash-lite | 2426 | 195 | 0.0000000 | - |
| 247 | 2027-01-20T09:00 | lead | gemini-3.5-flash-lite | 3991 | 115 | 0.0000000 | - |
| 248 | 2027-01-20T09:00 | outreach | gpt-4.1-mini | 1844 | 170 | 0.0010096 | - |
| 249 | 2027-01-21T14:00 | conversation | gpt-4.1-mini | 2269 | 140 | 0.0011316 | - |
| 250 | 2027-01-28T15:00 | pilot | gemini-3.5-flash-lite | 2364 | 197 | 0.0000000 | - |
| 251 | 2027-01-28T20:00 | pilot | gemini-3.5-flash-lite | - | - | 0.0000000 | yes |
| 252 | 2027-01-28T20:00 | pilot | gemini-3.5-flash-lite | 2464 | 140 | 0.0000000 | - |
| 253 | 2027-01-28T20:00 | pilot | gemini-3.5-flash-lite | 2507 | 178 | 0.0000000 | - |
