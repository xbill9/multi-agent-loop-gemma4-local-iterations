# How Many Loops? Tuning the Research Loop of a Local Multi-Agent App

A sibling of [multi-agent-loop-gemma4-local](https://github.com/xbill9/multi-agent-loop-gemma4-local): the same ADK 2.0 and A2A app (researcher, judge, content builder, orchestrator, web app) on Gemma 4 and llama.cpp, where the research loop is capped at a hardcoded 3 rounds. This repo makes the loop configurable and measures 1, 2, 3, 5 and 10 rounds with three model sizes, on an RTX 3050 and on a laptop CPU.

---

#### The Answer

🟢 **Run 2 rounds, with a fixed critique that asks for specifics.** That is the default here. Facts in the finished course, out of 10, averaged over 12 topics:

| Model | Codelab loop (judge decides, cap 3) | 2 rounds, fixed critique | Change, 95% interval |
| :--- | ---: | ---: | ---: |
| Gemma 4 E2B | 5.8 | 6.5 | +0.7 (-0.1 to +1.5) |
| Gemma 4 E4B | 6.9 | 7.8 | +0.9 (+0.1 to +1.9) |
| Gemma 4 12B | 6.8 | 7.7 | +0.9 (-0.4 to +2.1) |

The gain is about the same size for each model; only E4B's interval excludes zero. The second round and the fixed critique change together here, so the table does not say how much each contributes. The codelab column has the builder read every draft and verdict, where the original builder reads the whole session.

Run through the whole app, E2B on the laptop CPU points the same way. One course per topic on the same 12 topics; the codelab row keeps the original builder setting:

| Setup | Rounds | Facts | Change against the default, 95% interval | Unsourced figures, total | Seconds, median |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Codelab loop | 1.1 | 5.9 | -0.8 (-1.6 to +0.1) | 1 | 158 |
| 1 round | 1.0 | 5.8 | -0.8 (-1.8 to +0.1) | 3 | 145 |
| **2 rounds, fixed critique (default)** | 2.0 | **6.7** | - | 5 | 216 |
| 3 rounds, fixed critique | 3.0 | 6.3 | -0.3 (-1.2 to +0.3) | 8 | 325 |
| 2 rounds, `sourced` critique | 2.0 | 5.8 | -0.8 (-1.8 to -0.1) | 1 | 205 |

Counted inside each run, so that a lucky first draft does not matter, the second round adds +0.8 facts to the drafts (+0.4 to +1.2, 36 runs) and the third +0.2 (+0.0 to +0.4, 12 runs), with nothing new in 10 of the 12 third rounds. `scripts/rounds.py` prints this.

One 3-round course came back as the single word `content_builder` and scores 0; the other 11 average 6.9, the same as the default on those topics. The app now asks again when a reply is only the agent's own name.

The `sourced` critique tells the researcher to use only what its search returned. It ends with 1 unsourced figure and loses the extra facts, so the default stays `fixed`.

⚠️ **The extra facts come with extra unsourced figures.** Numbers of three or more digits that appear in none of the topic's source articles, total over the same 12 courses:

| Model | Codelab loop | 2 rounds, fixed critique | Change per course, 95% interval |
| :--- | ---: | ---: | ---: |
| Gemma 4 E2B | 0 | 4 | +0.3 (+0.1 to +0.6) |
| Gemma 4 E4B | 1 | 16 | +1.2 (+0.5 to +2.1) |
| Gemma 4 12B | 0 | 6 | +0.5 (+0.2 to +0.9) |

A figure missing from the articles can still be true; these were not checked one by one. Check the figures in a course before teaching from it.

❌ **3 rounds add nothing reliable over 2, and 10 can cost facts.** Fixed critique, builder reads every draft:

| Model | 1 round | 2 | 3 | 5 | 10 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| E2B | 6.0 | 6.5 | 6.7 | 6.8 | 6.3 |
| E4B | 6.1 | 7.8 | 7.8 | 7.2 | 6.5 |
| 12B | 6.5 | 7.7 | 6.8 | 7.0 | 7.2 |

⚠️ **The cap of 3 hardly matters in the original loop, because the judge ends it first.** It passed the first draft in 11 of 12 runs with E2B, 11 of 12 with E4B and 10 of 12 with 12B, including drafts holding 1 (E2B) and 3 (12B) of the 10 facts.

⚠️ **Looping on after a pass wears the draft down.** With the real judge, E4B's last draft goes from 6.7 facts in round 1 to 0.8 in round 10: later drafts turn into sign-off messages. 12B holds at 6.8.

---

#### GPU or CPU: What a Round Costs

Hardware sets the price of a round. Seconds for a whole course, summed from the median time of each step, one request at a time, fixed critique:

| Setup | 1 round | 2 | 3 | Each extra round |
| :--- | ---: | ---: | ---: | ---: |
| E2B, RTX 3050 | 19 | 27 | 34 | 8 |
| E4B, RTX 3050 | 28 | 40 | 52 | 12 |
| 12B, RTX 3050 | 37 | 59 | 82 | 22 |
| E2B, laptop CPU (i7-1360P) | 124 | 186 | 248 | 62 |

The 3050 runs use llama.cpp with a small draft model for speculative decoding; the CPU runs have none, so this compares each one's normal setup.

---

#### The Heuristic

1. **Time for only one round?** Run one.
2. **Otherwise run two**, and give the second a critique that asks for dates, people and figures.
3. **Stop there.** Ending the loop when a round adds few new names and numbers ran 2 to 6.5 rounds on average, and what the extra rounds found did not lead to better courses.

`LOOP_BUDGET_S=120` applies step 1 on any machine without a speed table: after each round the orchestrator starts another only if that round and the builder still fit, judged from how long the last round just took.

---

#### Run It

You need llama.cpp and the Gemma 4 exact Q4_0 files named in the [gemma4-dev](https://github.com/xbill9/gemma4-dev) rigs, whose `tpu.env` files `serve.sh` reads for paths.

```bash
make install             # requirements into the system python3
make serve               # E2B on an RTX 3050; M=e4b or M=12b, HW=cpu
make run                 # agents on :8001-:8004, web app on :8000
make smoke               # in a second terminal: six courses through the web app
make report              # recompute every table from results/
python3 scripts/rounds.py   # what each round added, whole-app runs
scripts/arms.sh cpu <label> e2b   # the whole-app comparison; stops and resumes
```

| Setting | Default | Meaning |
| :--- | :--- | :--- |
| `LOOP_MAX` | `2` | most research rounds |
| `LOOP_CRITIQUE` | `fixed` | `fixed`: one constant request for specifics, no model call; `sourced`: the same, limited to what the search returned; `judge`: the judge agent |
| `LOOP_STOP` | `never` | `never`: run `LOOP_MAX` rounds; `judge`: stop at a pass; `novelty`: stop when little is new |
| `LOOP_BUDGET_S` | `0` | seconds for the whole course; 0 is no limit |
| `BUILDER_CONTEXT` | `drafts` | `drafts`: every draft and verdict; `last`: the last draft and all feedback; `full`: the whole session |

The codelab's loop is `LOOP_MAX=3 LOOP_CRITIQUE=judge LOOP_STOP=judge BUILDER_CONTEXT=full make run`.

---

#### How It Was Measured

- **One run holds every cap.** Each run goes 10 rounds; its first N rounds are what a cap of N produces. The builder then writes a course from the first 1, 2, 3, 5 and 10 rounds.
- **Scoring is code.** 12 topics with 10 facts each (`scripts/facts.py`), every fact checked against the source articles.
- **Search is fixed.** The researcher searches saved copies of 15 Wikipedia articles, so every run sees the same results. The app itself searches live Wikipedia.
- **72 runs, 648 courses:** 12 topics, 3 models, 2 critiques, all on the 3050. The CPU timing runs cover 4 topics; the whole-app comparison (`scripts/arms.sh`) adds 60 E2B courses on the CPU.
- `scripts/batch.sh` reruns it; `results/` has every draft, verdict and course.

**Scope:** one run per topic, model and critique, so differences of a few tenths of a fact are within noise. The score counts whether facts are present and says nothing about style or teaching quality. "Codelab loop" is replayed from the recorded runs, with the builder reading every draft and verdict.

---

#### License

Code: Apache 2.0, from [GoogleCloudPlatform/devrel-demos](https://github.com/GoogleCloudPlatform/devrel-demos) by way of multi-agent-loop. `data/articles.json` and the quoted search results in `results/` are Wikipedia text, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), with article titles and revision ids in the file.
