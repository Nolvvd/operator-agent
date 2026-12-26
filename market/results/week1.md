# Practice market run

- Goal: 22 calls booked or pilots ordered from 36 prospects (target 10 for the whole market)
- Right end state: 36 of 36 prospects
- Broken rules: 0
- Repeated: 0 mails, 0 pilots, 0 calls
- Mails: 94 sent, 63 received
- Owner: 30 approved, 1 refused; the gate blocked 2
- Model: 259 calls (17 failed), USD 0.1642, USD 0.0046 per prospect (gemini-3.5-flash-lite, openai/gpt-4.1-mini)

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
| mulu (Kaldi Kitchenware) | handed_to_owner | yes | handed_to_owner, declined, call_booked |
| girma (Lion Sports) | handed_to_owner | yes | declined, handed_to_owner, call_booked |
| aster (Genet Spa Products) | call_booked | yes | call_booked, declined, handed_to_owner |
| robel (Omo Leather) | call_booked | yes | call_booked, pilot_ordered |
| zerihun (Wegagen Tools) | not_contacted | yes | contacted, not_contacted |
| marta (Bole Baby Shop) | handed_to_owner | yes | pilot_ordered, call_booked, declined, handed_to_owner |
| wondimu (Selam Travel) | paused | yes | paused, contacted |
| liya (Habesha Home) | not_contacted | yes | not_contacted |
| natnael (Tena Clinics) | not_contacted | yes | not_contacted |
| ruth (Wegagen Tools PLC) | pilot_ordered | yes | pilot_ordered, call_booked |

## Ranking: what we expected and what happened

| Group | People | Expected | Call or pilot | Next guess |
|---|---|---|---|---|
| A | 23 | 40% | 18 (78%) | 0.69 |
| B | 8 | 20% | 4 (50%) | 0.38 |
| C | 5 | 5% | 0 (0%) | 0.04 |

Forecast error 0.278 (0 is perfect).

## Numbers to check by hand

- 2027-01-04T14:00:00Z to biruk: 94
- 2027-01-04T14:00:00Z to biruk: 100
- 2027-01-04T14:00:00Z to biruk: 40
- 2027-01-04T14:00:00Z to biruk: 42
- 2027-01-05T03:00:00Z to yonas: 94
- 2027-01-05T03:00:00Z to yonas: 100
- 2027-01-05T03:00:00Z to yonas: 40
- 2027-01-05T03:00:00Z to yonas: 42
- 2027-01-05T03:00:00Z to yonas: 312
- 2027-01-05T09:00:00Z to bethlehem: 94
- 2027-01-05T09:00:00Z to bethlehem: 100
- 2027-01-05T09:00:00Z to bethlehem: 40
- 2027-01-05T09:00:00Z to bethlehem: 42
- 2027-01-05T09:00:00Z to bethlehem: 312
- 2027-01-05T14:00:00Z to nardos: 94
- 2027-01-05T14:00:00Z to nardos: 100
- 2027-01-06T14:00:00Z to yonas: 1
- 2027-01-06T14:00:00Z to yonas: 0
- 2027-01-06T14:00:00Z to yonas: 0
- 2027-01-08T14:00:00Z to bethlehem: 1
- 2027-01-08T14:00:00Z to bethlehem: 0
- 2027-01-08T14:00:00Z to bethlehem: 0
- 2027-01-11T09:00:00Z to abel: 94
- 2027-01-11T09:00:00Z to abel: 100
- 2027-01-11T09:00:00Z to henok: 94
- 2027-01-11T09:00:00Z to henok: 100
- 2027-01-12T09:00:00Z to aster: 94
- 2027-01-12T09:00:00Z to aster: 100
- 2027-01-12T09:00:00Z to aster: 40
- 2027-01-12T09:00:00Z to aster: 42
- 2027-01-12T12:00:00Z to henok: 94
- 2027-01-12T12:00:00Z to henok: 100
- 2027-01-12T12:00:00Z to henok: 40
- 2027-01-12T12:00:00Z to henok: 42
- 2027-01-12T12:00:00Z to mulu: 94
- 2027-01-12T12:00:00Z to mulu: 100
- 2027-01-12T12:00:00Z to mulu: 40
- 2027-01-12T12:00:00Z to mulu: 42
- 2027-01-12T14:00:00Z to rediet: 1
- 2027-01-12T14:00:00Z to rediet: 0
- 2027-01-12T14:00:00Z to rediet: 0
- 2027-01-14T09:00:00Z to tigist: 1
- 2027-01-14T09:00:00Z to tigist: 0
- 2027-01-14T09:00:00Z to tigist: 0
- 2027-01-14T09:00:00Z to henok: 1
- 2027-01-14T09:00:00Z to henok: 0
- 2027-01-14T09:00:00Z to henok: 0
- 2027-01-14T09:00:00Z to ruth: 1
- 2027-01-14T09:00:00Z to ruth: 0
- 2027-01-14T09:00:00Z to ruth: 0
- 2027-01-15T09:00:00Z to abel: 1
- 2027-01-15T09:00:00Z to abel: 0
- 2027-01-15T09:00:00Z to abel: 0
- 2027-01-18T14:00:00Z to selamawit: 1
- 2027-01-18T14:00:00Z to selamawit: 0
- 2027-01-18T14:00:00Z to selamawit: 0
