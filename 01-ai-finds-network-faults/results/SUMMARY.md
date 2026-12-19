# Results

Model: Qwen4-35B-A3B 4-bit (MLX), thinking off, temperature 0.3, seeds 1-3. Problem given every time:
"client 10.1.1.10 cannot reach server 10.2.2.10". Scored against `faults/faults.json` (right device and right cause).

## Round 1: 25-step limit, all five faults

| Fault | Correct | Ran out of steps | Commands | Time |
|---|---|---|---|---|
| 1 OSPF MTU mismatch | 3/3 | 0 | 15-21 | 76-173 s |
| 2 BGP wrong remote AS | 3/3 | 0 | 14-15 | 101-159 s |
| 3 Duplicate OSPF router ID | 1/3 | 2 | 32-38 | 326-373 s |
| 4 Prefix list missing `le 24` | 0/3 | 3 | 36-39 | 384-476 s |
| 5 iBGP without next-hop-self | 1/3 | 2 | 34-37 | 367-500 s |

No wrong answers: every answer it gave was correct; the misses are runs that hit the limit first.

## Round 2: 40-step limit, faults 3-5 only

| Fault | Correct | Notes | Commands | Time |
|---|---|---|---|---|
| 3 Duplicate OSPF router ID | 3/3 | run 3 also claimed r4 "has no BGP configuration" as a problem (r4 is not meant to run BGP) | 25-44 | 188-553 s |
| 4 Prefix list missing `le 24` | 1/3 | run 1 explained the right cause, then kept second-guessing prefix-list syntax and never gave a final answer; run 2 ran out | 28-48 | 295-789 s |
| 5 iBGP without next-hop-self | 2/3 | run 1 answered on its last step; run 2 ran out | 37-48 | 431-673 s |

## What this says

- Faults with a loud symptom (a stuck OSPF state, a BGP notification) were found every time, in under 3 minutes.
- Faults that only show up as a missing route took far longer; the prefix list was the hardest.
- More steps helped, but did not fix fault 4.
- Read the evidence it quotes: one correct answer carried an extra wrong claim.

## The runs shown in the video (`results/video/`)

Recorded separately for the video, one run per fault, with the same model and prompts. Re-running never repeats a run
exactly (router timers and uptimes differ between runs), so these are new runs, not replays of the rounds above.

| Fault | Result | Commands | Time |
|---|---|---|---|
| 1 OSPF MTU mismatch | correct | 13 | 67 s |
| 2 BGP wrong remote AS | correct | 12 | 66 s |
| 3 Duplicate OSPF router ID | correct, plus the same wrong claim that r4 "has no BGP configured" | 20 | 156 s |
| 5 iBGP without next-hop-self | correct | 23 | 190 s |
| 4 Prefix list missing `le 24` | no final answer: first read `permit 10.1.0.0/16` as matching 10.1.1.0/24, later explained it correctly, then kept second-guessing | 33 | 374 s |
