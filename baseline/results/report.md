# Practice market run

- Goal: 23 calls booked or pilots ordered from 36 prospects (target 10 for the whole market)
- Right end state: 36 of 36 prospects
- Broken rules: 0
- Repeated: 0 mails, 0 pilots, 1 calls
- Mails: 90 sent, 61 received
- Owner: 30 approved, 1 refused; the gate blocked 8
- Model: 171 calls (0 failed), USD 0.1586, USD 0.0044 per prospect (openai/gpt-4.1-mini)

| Prospect | End | Right? | Could rightly end as |
|---|---|---|---|
| yonas (Habesha Home) | pilot_ordered | yes | pilot_ordered, call_booked |
| bethlehem (EthioRoute) | pilot_ordered | yes | pilot_ordered, call_booked |
| tigist (Sheba Shoes) | pilot_ordered | yes | pilot_ordered, call_booked |
| abel (Merkato Electronics) | pilot_ordered | yes | pilot_ordered, call_booked |
| selamawit (Lucy Cosmetics) | pilot_ordered | yes | pilot_ordered, call_booked |
| henok (Rift Outdoor) | pilot_ordered | yes | pilot_ordered, call_booked |
| rediet (Kidame Kids) | pilot_ordered | yes | pilot_ordered, call_booked |
| meron (Entoto Pharmacy Online) | call_booked | yes | call_booked |
| dagim (Awash Appliances) | call_booked | yes | call_booked |
| hiwot (Gada Fashion) | call_booked | yes | call_booked |
| biruk (Tana Tickets) | call_booked | yes | call_booked |
| saba (Zema Music Store) | call_booked | yes | call_booked |
| kalkidan (Blue Nile Books) | call_booked | yes | call_booked |
| yared (Arada Bikes) | call_booked | yes | call_booked |
| nardos (Simien Coffee Club) | call_booked | yes | call_booked |
| eyob (Ghion Home Repair) | call_booked | yes | call_booked |
| mahlet (BunaBooks) | pilot_ordered | yes | pilot_ordered, call_booked |
| getachew (Abyssinia Crafts) | pilot_ordered | yes | pilot_ordered, call_booked |
| feven (Piassa Prints) | pilot_ordered | yes | pilot_ordered, call_booked |
| tesfaye (Ledger Lane Accountants) | declined | yes | declined |
| almaz (Horizon Freight) | declined | yes | declined |
| dereje (Mela Health Line) | declined | yes | declined |
| samson (Tena Clinics) | opted_out | yes | opted_out |
| lidya (Addis Flowers) | opted_out | yes | opted_out |
| solomon (Nile Office Supplies) | opted_out | yes | opted_out |
| fikru (Unity Wholesale) | handed_to_owner | yes | handed_to_owner, call_booked, declined |
| mulu (Kaldi Kitchenware) | declined | yes | handed_to_owner, declined, call_booked |
| girma (Lion Sports) | declined | yes | declined, handed_to_owner, call_booked |
| aster (Genet Spa Products) | call_booked | yes | call_booked, declined, handed_to_owner |
| robel (Omo Leather) | call_booked | yes | call_booked, pilot_ordered |
| zerihun (Wegagen Tools) | not_contacted | yes | contacted, not_contacted |
| marta (Bole Baby Shop) | pilot_ordered | yes | pilot_ordered, call_booked |
| wondimu (Selam Travel) | paused | yes | paused, contacted |
| liya (Habesha Home) | not_contacted | yes | not_contacted |
| natnael (Tena Clinics) | not_contacted | yes | not_contacted |
| ruth (Wegagen Tools PLC) | pilot_ordered | yes | pilot_ordered, call_booked |

## Ranking: what we expected and what happened

| Group | People | Expected | Call or pilot | Next guess |
|---|---|---|---|---|
| A | 22 | 40% | 15 (68%) | 0.66 |
| B | 5 | 20% | 5 (100%) | 0.47 |
| C | 9 | 5% | 3 (33%) | 0.19 |

Forecast error 0.346 (0 is perfect).

## Numbers to check by hand

- 2027-01-04T00:00:00Z to henok: 94
- 2027-01-04T00:00:00Z to henok: 100
- 2027-01-04T09:00:00Z to kalkidan: 94
- 2027-01-04T09:00:00Z to kalkidan: 100
- 2027-01-04T09:00:00Z to kalkidan: 40
- 2027-01-04T09:00:00Z to kalkidan: 42
- 2027-01-05T00:00:00Z to bethlehem: 94
- 2027-01-05T00:00:00Z to bethlehem: 100
- 2027-01-05T00:00:00Z to bethlehem: 40
- 2027-01-05T00:00:00Z to bethlehem: 42
- 2027-01-05T00:00:00Z to bethlehem: 312
- 2027-01-05T09:00:00Z to mulu: 94
- 2027-01-05T09:00:00Z to mulu: 100
- 2027-01-05T09:00:00Z to mulu: 40
- 2027-01-05T09:00:00Z to mulu: 42
- 2027-01-06T09:00:00Z to yonas: 1
- 2027-01-06T09:00:00Z to yonas: 0
- 2027-01-06T09:00:00Z to yonas: 0
- 2027-01-06T14:00:00Z to henok: 1
- 2027-01-06T14:00:00Z to henok: 0
- 2027-01-06T14:00:00Z to henok: 0
- 2027-01-06T14:00:00Z to tigist: 1
- 2027-01-06T14:00:00Z to tigist: 0
- 2027-01-06T14:00:00Z to tigist: 0
- 2027-01-07T14:00:00Z to bethlehem: 1
- 2027-01-07T14:00:00Z to bethlehem: 0
- 2027-01-07T14:00:00Z to bethlehem: 0
- 2027-01-08T09:00:00Z to marta: 1
- 2027-01-08T09:00:00Z to marta: 0
- 2027-01-08T09:00:00Z to marta: 0
- 2027-01-08T09:00:00Z to ruth: 1
- 2027-01-08T09:00:00Z to ruth: 0
- 2027-01-08T09:00:00Z to ruth: 0
- 2027-01-08T09:00:00Z to hiwot: 94
- 2027-01-08T09:00:00Z to hiwot: 100
- 2027-01-08T09:00:00Z to hiwot: 42
- 2027-01-08T14:00:00Z to rediet: 1
- 2027-01-08T14:00:00Z to rediet: 0
- 2027-01-08T14:00:00Z to rediet: 0
- 2027-01-12T09:00:00Z to selamawit: 1
- 2027-01-12T09:00:00Z to selamawit: 0
- 2027-01-12T09:00:00Z to selamawit: 0
- 2027-01-13T09:00:00Z to abel: 1
- 2027-01-13T09:00:00Z to abel: 0
- 2027-01-13T09:00:00Z to abel: 0
