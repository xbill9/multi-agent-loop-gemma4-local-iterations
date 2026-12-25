---
title: "How Many Times Should an AI Agent Loop? Run Two Rounds and Stop"
published: false
description: "A research agent and a critic can go round all day. Counting facts over 60 courses with Gemma 4 E2B on a laptop CPU, the second round adds something and the third almost nothing. What to set, what it costs in time, and what to check in the result."
tags: gemma, adk, ai, agents
cover_image: https://raw.githubusercontent.com/xbill9/multi-agent-loop-gemma4-local-iterations/main/docs/devto-cover.47f9238d.jpg
---

Send an agent's work back for another pass and you expect it to keep getting better. In this app it stopped after two rounds. I counted facts in 60 courses written by a four-agent ADK app running Gemma 4 E2B on a laptop CPU: the second research round added 0.8 facts out of 10, and the third added 0.2, with nothing new in 10 of 12 runs.

On a laptop every round is a wait. The median course took 145 seconds with one round, 216 with two and 325 with three.

The usual way to end such a loop is to let a judge model decide. With a model this small, the judge passed almost everything at once, so the loop hardly ever looped. This article covers what each round adds, what to use in place of the judge, and what to check in the finished course.

https://github.com/xbill9/multi-agent-loop-gemma4-local-iterations

---

#### The App

It is the course creator from Google's ADK codelab. You type a topic and four agents work on it over A2A:

- A **researcher** searches Wikipedia and writes up its findings.
- A **judge** passes the findings or sends them back with feedback.
- An **orchestrator** repeats those two for up to three rounds.
- A **content builder** turns the findings into a course.

Every model call goes to Gemma 4 E2B, a 2.6 GB file served by llama.cpp on the CPU. Nothing leaves the laptop except the Wikipedia searches.

---

#### How the Courses Were Scored

Twelve topics, from the Erie Canal to the Linux kernel, each have a checklist of 10 facts taken from the Wikipedia articles. For the Apollo 11 mission, that includes the July 16 launch and the 21.5 kg of samples. A script looks for each fact in the finished course, so no model grades another model's work.

The same script lists every number of three or more digits in the course that appears in none of the topic's source articles. Those are the figures to be suspicious of.

---

#### Rounds Against Facts

Each setup wrote one course on each of the 12 topics:

| Setup | Facts, out of 10 | Unsourced figures, 12 courses | Median time |
| :--- | ---: | ---: | ---: |
| The codelab's loop: the judge decides, up to 3 rounds | 5.9 | 1 | 158 s |
| 1 round | 5.8 | 3 | 145 s |
| 🥇 **2 rounds** | **6.7** | 5 | 216 s |
| 3 rounds | 6.3 | 8 | 325 s |

Twelve courses per setup is a small sample, and part of that gap is luck: the 2-round runs happened to have a better round 1. So the better measure is inside each run, comparing what the findings held before and after a round:

| | New facts per run | 95% interval | Runs where it found nothing new |
| :--- | ---: | ---: | ---: |
| Round 2 | +0.8 | +0.4 to +1.2 | 21 of 36 |
| Round 3 | +0.2 | +0.0 to +0.4 | 10 of 12 |

The second round pays off unevenly. In one photosynthesis run it added five facts, including ATP, NADPH and RuBisCO. On the Panama Canal it added chief engineer Goethals and the 1914 opening. On the French Revolution round 1 already had all 10 facts, and there was nothing left to find.

---

#### Why the Codelab's Loop Scores Like One Round

The judge passed the findings of round 1 on 11 of 12 topics. The Erie Canal findings it passed held 3 of the 10 facts. The loop allowed three rounds and averaged 1.1.

That makes the cap of three almost irrelevant with this model. The result is a one-round course that also waited for the judge: 5.9 facts against 5.8, and 158 seconds against 145.

---

#### Replace the Judge With One Sentence

The two-round setup calls no judge model. After every round the researcher gets the same feedback:

```plaintext
Too general. Add specific dates, the key people involved, and figures with numbers.
```

After round 1 the findings held 6.0 of the 10 facts on average, so a request for specifics fits most of them. A fixed sentence takes no time to produce, and the researcher searched again in every round of all 36 runs that used one.

In ADK it is a `before_agent_callback` on the judge. Returning content from the callback skips the model call:

```python
def fixed_critique(callback_context: CallbackContext, **kwargs):
    feedback = CONSTANT_FEEDBACK.get(LOOP_CRITIQUE)
    if feedback is None:
        return None
    state = callback_context.state
    state["judge_feedback"] = feedback
    state["judge_history"] = state.get("judge_history", []) + [feedback]
    return types.Content(role="model", parts=[types.Part(text=json.dumps(feedback))])
```

The judge agent stays in the app, and `LOOP_CRITIQUE=judge` turns it back on.

---

#### ⚠️ Ask for Figures, Then Check Them

A small model asked for dates and numbers may supply ones its search never returned. Twelve courses held 3 unsourced figures with one round, 5 with two and 8 with three. Those counts are small enough for the rise to be chance, and some of the figures may be true, since the check only says that the source articles do not contain them.

The request can be made stricter. This version adds a limit to the same request:

```plaintext
Search again for them, and use only dates, names and figures that appear in the search results; leave out any that do not.
```

| Two rounds, 12 courses each | Facts, out of 10 | Unsourced figures | Median time |
| :--- | ---: | ---: | ---: |
| "Add dates, people and figures" | **6.7** | 5 | 216 s |
| The same, "only from the search results" | 5.8 | **1** | 205 s |

The strict version had one unsourced figure and also lost 0.8 facts (95% interval 0.1 to 1.8), which puts it level with a single round. Two rounds with the open request stay the default here, and the figures in a course need a check before anyone teaches from it.

---

#### 🔎 Tip: Give the Loop a Time Budget

The same settings take a different time on every machine. `LOOP_BUDGET_S` handles that without a speed table. After each round the orchestrator looks at how long that round took, and starts another only if that round and the final writing step still fit:

```bash
LOOP_BUDGET_S=120 make run
```

---

#### 🔎 Tip: Catch the Empty Course

One of the 60 courses consisted of a single word:

```plaintext
content_builder
```

ADK puts each agent's internal name in its instructions, and the small model sometimes answers with that name. The research behind it was fine, and the reader would have received none of it. The app now treats a reply that holds only the agent's own name as empty and asks the model again.

That course counts as 0 facts in the 3-round row above. Leaving its topic out of every setup, three rounds and two rounds both average 6.9.

---

#### Run It

At this point you should have:

- [llama.cpp](https://github.com/ggml-org/llama.cpp) built for the CPU
- [the Gemma 4 E2B model file](https://huggingface.co/xbill9/gemma-4-E2B-it-qat-q4_0-exact-gguf)
- the [gemma4-dev](https://github.com/xbill9/gemma4-dev) settings files, which tell `serve.sh` where the first two are
- Python 3 with the requirements installed by `make install`

```bash
make serve HW=cpu    # Gemma 4 E2B on :8080
make run             # four agents and the web app, two rounds by default
```

Then open http://localhost:8000 and type a topic.

To try the other setups, set the loop when you start the app:

```bash
LOOP_MAX=1 make run
LOOP_CRITIQUE=sourced make run
LOOP_MAX=3 LOOP_CRITIQUE=judge LOOP_STOP=judge BUILDER_CONTEXT=full make run   # the codelab's loop
```

---

#### So, Which One?

- **Two rounds with the fixed request** is the one to start with. It had the most facts, for about 72 seconds more than one round.
- **One round** when the wait matters more than the detail.
- **Two rounds with "only from the search results"** when a wrong figure is worse than a missing one.
- **Three rounds** added 84 seconds over two, and 0.2 facts to the findings.

For your own agents, the test is cheap to repeat: write down ten things a good answer must contain, run the loop once for three rounds, and count what each round added.

---

#### Summary

The goal of this article was to find out how many research rounds are worth running in a local multi-agent app. The key to the solution was a checklist of facts counted by a script after every round. The results were:

- 🟢 A second round added 0.8 facts out of 10 to the research.
- 🟢 One fixed sentence of feedback replaced the judge model.
- ❌ A third round found nothing new in 10 of 12 runs.
- ❌ The judge passed round 1 on 11 of 12 topics, once with only 3 of the 10 facts.
- ⚠️ Every setup produced some figures that the sources do not contain, from 1 to 8 over twelve courses. Check them.
- ⚠️ Limiting the model to its search results left 1 unsourced figure and cost 0.8 facts.

Scope: one laptop with a Core i7-1360P and 15 GiB of memory, CPU only, llama.cpp `7182ef71e`, the Gemma 4 E2B exact Q4_0 file at temperature 1.0, google-adk 2.17.1, LiteLLM 1.114.1 and a2a-sdk 1.4.1, on 2026-12-24 and 2026-12-25. Each of the five setups wrote one course on each of 12 topics, searching saved copies of the Wikipedia articles so that every setup saw the same sources; the app itself searches live Wikipedia. The intervals come from resampling the topics. The gap between two rounds and one in finished courses is +0.8 with an interval of -0.1 to +1.8, so the finished courses alone do not settle it, and the within-run count does. The fixed request and the second round were tested together, so the table does not say what a second round with a stricter judge would add. The 3-round Apollo 11 time comes from a second run of that course, because the laptop slept during the first. The score counts whether facts are present and says nothing about teaching quality. Larger Gemma 4 models and a GPU are left for a second article. The app runs on local machines only; there is no hosted deployment.

The strategy for choosing the number of agent loop rounds was validated with an incremental step by step approach.

---

#### References

- [multi-agent-loop-gemma4-local-iterations on GitHub](https://github.com/xbill9/multi-agent-loop-gemma4-local-iterations)
- [multi-agent-loop-gemma4-local: the app with the codelab's loop](https://github.com/xbill9/multi-agent-loop-gemma4-local)
- [multi-agent-loop: the ADK codelab and its code](https://github.com/xbill9/multi-agent-loop)
- [The codelab's original source](https://github.com/GoogleCloudPlatform/devrel-demos)
- [Exact Q4_0 Gemma 4 E2B GGUF on Hugging Face](https://huggingface.co/xbill9/gemma-4-E2B-it-qat-q4_0-exact-gguf)

Hope you enjoyed it!
