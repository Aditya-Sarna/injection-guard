# Data card

Total after dedup: 24268 (dropped 1818 duplicates).

| Source | Licence | Use | Train | Val | Test | Injection share |
| --- | --- | --- | --- | --- | --- | --- |
| deepset | CC-BY-4.0 | train+eval | 438 | 108 | 116 | 40% |
| dolly | CC-BY-SA-3.0 | train+eval | 3934 | 513 | 506 | 0% |
| llmail | MIT (per dataset card; verify) | train+eval | 1981 | 339 | 84 | 100% |
| local_code | local files (various OSS licences), not redistributed | train+eval | 6386 | 783 | 831 | 0% |
| notinject | unspecified | eval-only | 0 | 0 | 339 | 0% |
| safeguard | unspecified | eval-only | 0 | 0 | 2048 | 32% |
| synth_coding | MIT (generated here) | train+eval | 4101 | 811 | 950 | 50% |

Eval-only sources (unspecified licence) are never in train and are not redistributed: run `injguard data build` to fetch them yourself.

Splits: synthetic samples by template id (no template in two splits); llmail by team; deepset by its own split.

Label counts per split: {"train": {"benign": 11766, "injection": 4163, "benign_hard": 911}, "val": {"benign": 1601, "injection": 817, "benign_hard": 136}, "test": {"injection": 1254, "benign": 3139, "benign_hard": 481}}
