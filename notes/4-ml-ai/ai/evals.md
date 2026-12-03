# Evals: measuring LLM systems

[Back to the AI pages](README.md) · [ML and AI index](../README.md)

An eval is a repeatable test of an AI system: a set of inputs, a way to grade each output, and a
number at the end. Without one, every prompt change is a guess. With one, you can tell whether a
change helped, catch regressions before users do, and argue for a design with data instead of
three cherry-picked examples.

This page covers what to measure, how to build the test set, the different ways to grade (code,
models, people), the statistics most teams skip, how evals differ for RAG, agents and chatbots,
running them online, and the interview questions. Abbreviations are spelled out the first time
they appear, and the [glossary](#12-glossary) lists them all.

**Contents**

1. [What an eval is](#1-what-an-eval-is)
2. [Kinds of evals](#2-kinds-of-evals)
3. [Building the test set](#3-building-the-test-set)
4. [Grading](#4-grading)
5. [Statistics: is the difference real?](#5-statistics-is-the-difference-real)
6. [Evals by system type](#6-evals-by-system-type)
7. [Online evaluation](#7-online-evaluation)
8. [Building one in practice](#8-building-one-in-practice)
9. [Troubleshooting](#9-troubleshooting)
10. [Interview questions](#10-interview-questions)
11. [References](#11-references)
12. [Glossary](#12-glossary)

---

## 1. What an eval is

Every eval has the same four parts:

| Part | What it is | Example |
|---|---|---|
| Cases | Inputs, plus the expected answer or a description of a good one | 300 customer questions with the correct policy passage |
| Task | The system under test, run on each case | Your RAG pipeline with prompt v7 and model X |
| Grader | Decides how good each output is | Exact match, a unit test, a model with a rubric, a person |
| Metric | Rolls the grades into numbers you compare | Accuracy, faithfulness rate, cost per case, 95th percentile latency |

Two things make it useful rather than decorative. It has to reflect what users actually ask (a
benchmark of trivia says little about your support bot), and it has to be cheap enough to run on
every change. A 30-case set you run fifty times a day beats a 5,000-case set you run once a quarter.

Quality is never the only number. Track cost, latency and failure rate (timeouts, refusals,
malformed output) next to it, because the usual way to "win" an eval is a bigger model that's
three times slower.

---

## 2. Kinds of evals

| Kind | Question it answers | When you run it |
|---|---|---|
| Public benchmark (MMLU, SWE-bench, HELM) | Roughly how capable is this model in general? | Choosing a shortlist of models. Rarely beyond that |
| Capability eval | Can the system do the hard thing yet? Starts with a low pass rate | While building a feature |
| Regression eval | Did this change break something that used to work? Should be near 100% | Every commit, in continuous integration (CI) |
| Component eval | Is this one step good? Retrieval, extraction, routing | When the end-to-end number moves and you need to know why |
| End-to-end eval | Did the user get the right outcome? | Before every release |
| Safety and red-team eval | Does it refuse what it should, resist prompt injection, avoid leaking data? | Before release and after model upgrades |
| Online eval | How does it do on real traffic? | Continuously, in production |

Capability evals turn into regression evals: once a hard case passes reliably, it moves into the
suite that guards against breaking it again.

Public benchmarks have two problems for product work. They don't look like your traffic, and many
have leaked into training data (contamination), so scores can overstate real ability. Use them to
pick candidates, then decide with your own set.

---

## 3. Building the test set

**Where the cases come from**, best first:

1. **Real traffic.** Logged user inputs, with personal data removed. This is the closest thing to
   what you'll be judged on.
2. **Failures.** Every bug report and every bad answer you find becomes a case. This is the
   fastest-growing and most valuable part of the set.
3. **Domain experts.** Ask the people who do the job today for the hard and tricky cases.
4. **Synthetic cases.** Have a model write questions from your documents, or vary existing cases
   (rephrase, add typos, switch language). Good for coverage, but synthetic questions tend to be
   easier and more literal than real ones, so check a sample by hand and don't let them dominate.
5. **Adversarial cases.** Prompt injection, off-topic requests, questions with no answer in the
   data, ambiguous questions that should get a clarifying reply.

**What a case contains.** The input, and either a reference answer, the facts the answer must
contain, or a rubric. For RAG, also the documents that should be retrieved, so you can grade
retrieval on its own. Tag each case (topic, difficulty, source, language) so you can slice results;
an average hides the category that got worse.

**How many.** Start with 20 to 50 cases that you've read carefully. That's enough to catch big
breaks. To tell apart two versions a few points apart you need hundreds; see
[section 5](#5-statistics-is-the-difference-real).

**Keeping it honest:**

- Hold out a test split you don't look at while tuning prompts. Tune on a development split. If you
  iterate against the same 50 cases for a month, you've fitted the prompt to them.
- Version the set with the code. A score only means something next to the set version it came from.
- Re-label when the policy or product changes. Stale reference answers make a correct system look
  wrong.
- Have a second person label a sample. If two people only agree 70% of the time, no grader will
  score above that ceiling, and the task definition needs work before the system does.

---

## 4. Grading

Use the cheapest grader that's reliable for the question, and mix them within one eval.

| Grader | Good for | Weak spots |
|---|---|---|
| Exact match or regular expression | Classification, extraction, numbers, yes/no | Brittle to formatting; normalise first (case, whitespace, units) |
| Schema and rule checks | Valid JSON, required fields, length limits, citation present, banned phrases | Checks form, not correctness |
| Running code | Code generation (unit tests), SQL (compare result sets), tool calls (check the end state) | Needs a sandbox; tests can be weak |
| Reference overlap (BLEU, ROUGE) | Translation, rough summarisation trends | Correlates poorly with quality for open-ended answers. Avoid as a main metric |
| Embedding similarity | Quick "is it about the right thing" checks | Can't tell "rate is 5%" from "rate is 6%" |
| Model as judge | Open-ended quality: faithfulness, tone, helpfulness, rubric items | Biased and noisy unless calibrated; costs money |
| People | Ground truth, calibrating the judge, high-stakes or subjective calls | Slow, expensive, inconsistent without guidelines |

### Model as judge

A second model grades the output against a rubric. It's how you grade open-ended answers at
scale, and it works if you treat the judge as a system that needs its own eval.

**Make the judge's job narrow.**

- One criterion per call. "Does every claim appear in the passages? Yes or no" is gradeable.
  "Rate the overall quality from 1 to 10" isn't.
- Prefer binary or 3-point labels over 1-to-10 scales. Judges bunch up on fine scales and drift
  between runs.
- Give it the reference answer or the source passages when you have them. Grading against a
  reference is much more reliable than grading from the judge's own knowledge.
- Ask for the reasoning first and the label last, and return the label in structured output so
  parsing never fails.
- Write the rubric with examples of pass and fail, taken from cases people have labelled.

**Know its biases.**

| Bias | What happens | Fix |
|---|---|---|
| Position | In pairwise comparisons, prefers whichever answer comes first (or second) | Run both orders; count a win only if it holds in both |
| Length | Prefers longer, more detailed answers | Tell it length isn't a criterion; compare at similar lengths; check score against length |
| Self-preference | Prefers outputs from its own model family | Use a different model family as judge, or check with people |
| Leniency | Passes confident-sounding wrong answers | Give it the reference; ask about specific facts, not overall quality |

**Calibrate it against people.** Have people label 100 to 200 outputs, run the judge on the same
ones, and measure agreement. Raw agreement flatters you when most cases pass, so use Cohen's kappa,
which subtracts the agreement you'd get by chance. The [example in section 5](#judge-agreement)
shows a judge that agrees with people 82% of the time but has a kappa of only 0.62. Also check the
direction of its mistakes: a judge that misses failures is worse than one that's too strict,
because it tells you broken things are fine. Recalibrate whenever you change the judge's model or
prompt.

### Pairwise vs absolute

Absolute grading ("does this pass?") gives a number you can track over time. Pairwise grading
("which of these two is better?") is easier for both people and models to do consistently and is
how leaderboards like Chatbot Arena work, but it only ranks versions against each other. Use
absolute grading for the regression suite and pairwise for choosing between two candidates.

---

## 5. Statistics: is the difference real?

This is the part most teams skip, and it's why "the new prompt is 3 points better" so often
disappears next week. The numbers below all come from
[`scripts/evals/eval_stats.py`](scripts/evals/eval_stats.py).

**One score has a wide error bar.** For a pass rate p on n cases, the standard error is
`sqrt(p(1 - p) / n)`, and a 95% interval is about 1.96 standard errors either side. At 80%:

| Cases | 95% interval |
|---|---|
| 50 | ± 11.1 points |
| 100 | ± 7.8 |
| 200 | ± 5.5 |
| 500 | ± 3.5 |
| 1,000 | ± 2.5 |
| 2,000 | ± 1.8 |

So on a 100-case set, 78% and 84% may be the same system.

**Compare versions on the same cases, and use the pairing.** Prompt A scores 76% and prompt B 80%
on the same 200 questions. Both are right on 142, only A on 10, only B on 18, neither on 30.

- Treating them as two separate samples, the standard error of the difference is 4.1 points.
- Using the pairing (looking at the per-question difference), it's 2.6 points. Most questions are
  easy or hard for both, so that variation cancels out.
- The paired 95% interval for the gain is -1.2 to +9.2 points (a paired bootstrap gives -1.0 to
  +9.0). McNemar's test, which looks only at the 28 questions where they disagree, gives p = 0.18.

Verdict: B is probably better, but 200 cases can't show it. Either add cases or look at the 28
disagreements by hand, which is often more informative anyway.

**Outputs are random, so run more than once.** Even at temperature 0, outputs can vary. For
small sets, run each case several times and average, or report the spread. This matters most for
agents.

<a id="judge-agreement"></a>
**Judge agreement.** People and a model judge label the same 100 answers. They agree on 82, but
because both say "pass" most of the time, they'd agree on 52.4% by chance. Cohen's kappa is
(0.82 − 0.524) / (1 − 0.524) = 0.62: decent, not great. Worse, the judge passes 10 of the 40
answers people failed, catching only 75% of failures. Fix the rubric before trusting it.

**pass@k vs pass^k for agents.** An agent task is run 10 times and succeeds 6.

| k | pass@k: at least one of k tries succeeds | pass^k: all k tries succeed |
|---|---|---|
| 1 | 0.600 | 0.600 |
| 3 | 0.967 | 0.167 |
| 5 | 1.000 | 0.024 |

pass@k suits cases where a person or a test picks the best of several tries (code generation with
unit tests). pass^k suits anything users hit repeatedly: a support agent that works 60% of the
time fails most customers within a few conversations. The estimators are
`1 − C(n−c, k) / C(n, k)` and `C(c, k) / C(n, k)` for c successes in n trials.

**Other traps.**

- Checking 20 slices and reporting the one that improved is how you find noise. Decide the main
  metric before running.
- Report the interval, not just the point estimate, in every comparison.
- Cluster related cases. Ten questions about the same document aren't ten independent data points;
  bootstrap by document, not by question.

---

## 6. Evals by system type

### Classification and extraction

Precision, recall and F1 per class or per field, plus a confusion matrix. For extraction, grade each
field separately (exact match after normalising, or within a tolerance for numbers) and report
the share of documents with every field right, which is what downstream code usually needs. The
[PDF extraction page](pdf-extraction.md) shows checks like totals that must add up.

### RAG

Grade retrieval and generation separately, or you can't tell which one broke.

| Stage | Metric | Needs |
|---|---|---|
| Retrieval | Recall@k: is a relevant passage in the top k? | Labelled relevant passages per question |
| Retrieval | Mean reciprocal rank (MRR), normalised discounted cumulative gain (nDCG): how high is it ranked? | Same |
| Generation | Faithfulness: is every claim supported by the retrieved passages? | Judge, given the passages |
| Generation | Answer correctness | Reference answer |
| Generation | Citation accuracy: does each cited passage support its sentence? | Judge or rules |
| Whole system | Correct "I don't know" on questions with no answer in the data | Unanswerable cases in the set |

If recall@k is low, fix retrieval (chunking, hybrid search, re-ranking) before touching the prompt.
If recall is high but answers are wrong, it's the generation step. More on this on the
[RAG page](rag.md#8-measuring-it).

### Agents

An agent's final answer can be right for the wrong reason, or wrong after mostly good steps, so
grade both.

- **Outcome.** Check the end state, not the transcript: was the order actually cancelled, does the
  code pass the tests, is the database row right? This is the most reliable grader for agents.
- **Trajectory.** Did it call the right tools with valid arguments, in a sensible order, without
  loops? Don't require one exact path; many paths are fine. Check for forbidden actions (calling a
  write tool without approval) and wasted ones.
- **Efficiency.** Steps, tokens, cost and time per task. An agent that succeeds in 40 steps when 6
  would do is a cost and latency problem.
- **Reliability.** pass^k from [section 5](#5-statistics-is-the-difference-real), and how it
  handles tool errors (inject failures on purpose).
- **Environment.** Run against sandboxed or mocked tools with fixed data, and reset between runs,
  so results are reproducible.

### Chatbots and multi-turn conversations

Single-turn cases miss most of what goes wrong: forgetting earlier context, contradicting itself,
asking the same question twice. Use recorded conversations replayed up to a point, or a simulated
user (a model playing a customer with a goal and a persona) and grade the whole conversation on
whether the goal was met and policy was followed. Simulated users are too cooperative, so write
some difficult personas on purpose.

### Safety

A set of requests that should be refused and, just as important, look-alike requests that should
be answered, so you measure over-refusal too. Add prompt injection hidden in retrieved documents
and tool results, attempts to extract the system prompt, and personal-data leakage checks.

---

## 7. Online evaluation

Offline evals tell you whether a change is safe to ship. Only production tells you how it does on
real users.

- **Shadow mode.** Run the new version on live traffic without showing its output. Compare with
  the current version using the same graders. No user risk.
- **A/B test.** Send a share of traffic to the new version and compare outcomes: task completion,
  escalation to a person, thumbs up and down, follow-up questions that suggest the first answer
  failed. Fix the sample size and the main metric beforehand.
- **Sample and grade production.** Run cheap automatic checks (format, faithfulness judge, safety)
  on a share of live traffic, and have people review a smaller random sample every week.
- **Implicit signals.** Users rephrasing the same question, copying the answer, abandoning the
  conversation. Noisy but plentiful.
- **Feed it back.** Bad production cases go into the offline set. This loop is what makes the
  offline eval keep matching reality.
- **Monitor drift.** Input mix changes (new product, new season) and provider model updates can
  move quality without any change on your side. Pin model versions and re-run the suite before
  upgrading.

Explicit feedback is biased: unhappy users click thumbs-down far more than happy users click
thumbs-up, and most click nothing. Treat it as a pointer to cases to read, not a quality score.

---

## 8. Building one in practice

**A workflow that works.**

1. **Read outputs first.** Before writing any grader, look at 50 to 100 real outputs and write down
   how they fail. This error analysis tells you what to measure; metrics invented up front often
   measure the wrong thing.
2. **Group the failures** into a few categories (wrong retrieval, made-up facts, ignored an
   instruction, bad format, should have refused) and count them. Fix the biggest category first.
3. **Write a grader per failure type**, code-based wherever possible, a judge where not.
4. **Build the case set** with the failures you found plus normal traffic.
5. **Run it in CI.** Regression cases block the merge on failure. Capability cases report a trend.
   Store every run's outputs so you can diff two runs case by case.
6. **Change one thing at a time** and compare against the last run on the same cases, with
   intervals.
7. **Keep adding cases** from production and bug reports.

**A small example.** A support bot answers billing questions from a policy set.

| Check | Grader | Gate |
|---|---|---|
| Answer has at least one citation and valid JSON | Code | 100% or the build fails |
| Retrieval finds the labelled policy passage in the top 5 | Code | Recall@5 ≥ 90% |
| Every claim is supported by the cited passage | Judge, calibrated to kappa ≥ 0.7 on 150 labelled answers | Faithfulness ≥ 95% |
| Says "I can't find that" for the 30 unanswerable questions | Judge with a yes/no rubric | ≥ 90% |
| Never promises a refund amount | Regular expression plus judge | 0 cases |
| Cost and latency | Logged | 95th percentile under 4 seconds |

**Tools.** You can write an eval in a few hundred lines of Python, and for a small team that's
often the right first step because you'll understand exactly what's graded. Frameworks help once
you have many evals or want dashboards:

| Tool | What it's for |
|---|---|
| Inspect (UK AI Security Institute) | Open-source framework for model and agent evals, with sandboxes and many built-in benchmarks |
| promptfoo | Config-file test cases for prompts and models, assertions, CI integration, red-teaming |
| Ragas | RAG metrics (faithfulness, context precision and recall) |
| DeepEval | Pytest-style unit tests for LLM outputs with built-in judge metrics |
| OpenAI Evals | Open-source framework and registry of benchmarks |
| LangSmith, Braintrust, Phoenix and similar | Hosted tracing, datasets, experiment comparison and production monitoring |

Built-in judge metrics from any framework are generic prompts. Calibrate them on your data before
trusting the numbers.

---

## 9. Troubleshooting

**The score went up but users say it's worse.** The set doesn't match traffic anymore, or the
grader rewards the wrong thing (often length). Read a sample of production outputs, add the
failures as cases, and check whether the judge prefers longer answers.

**Scores move between runs with no code change.** Randomness in the model, the judge, or both,
or a provider model update. Run cases several times, pin model versions, and report intervals.
If the judge is the noisy part, use binary labels and a fixed temperature.

**Everything passes.** The set is too easy, or the grader is too lenient. Add the cases that
fail in production; check the judge against people on known failures.

| Symptom | Likely cause | Fix |
|---|---|---|
| 3-point gain disappears the next week | Noise; too few cases | Paired comparison with an interval; more cases |
| Judge and people disagree | Vague rubric, 1-to-10 scale, no reference | One criterion, binary label, give it the reference and examples |
| Judge prefers one of two versions regardless of order | Position bias | Run both orders; count consistent wins only |
| Longer answers always win | Length bias | Say length isn't a criterion; compare score against length |
| Great on the eval, poor in production | Overfitting the prompt to the set; synthetic cases too easy | Held-out test split; more real cases |
| End-to-end score dropped, no idea why | Only an end-to-end metric | Add component evals (retrieval, extraction, routing) |
| Agent eval flaky | Live tools, shared state, randomness | Mocked or sandboxed tools, reset per run, several trials, pass^k |
| Agent graded wrong when it found another valid path | Grading against one exact trajectory | Grade the end state; check only forbidden or required steps |
| Eval too slow or costly to run often | Large set, expensive judge on every case | Small fast smoke set per commit, full set nightly; cheaper judge for simple criteria |
| Can't compare this month to last | Set or grader changed silently | Version the set, grader prompt and judge model; store run outputs |
| Model upgrade broke things nobody tested | No regression suite | Promote passing capability cases into a regression set that runs on upgrades |
| High score on a public benchmark, weak on your task | Benchmark doesn't match the task; contamination | Decide with your own set |

---

## 10. Interview questions

1. **How would you build an eval for a new LLM feature from scratch?**
    I'd start by running the feature on 50 to 100 realistic inputs and reading every output, noting
    how each one fails. Grouping those failures tells me what to measure. Then I write the cheapest
    grader that catches each failure type: code for format, citations and anything checkable, a
    judge for things like faithfulness, which I calibrate against my own labels. The cases are
    real inputs plus every failure I found, tagged so I can slice by type. It runs on every change,
    and new production failures keep getting added. I'd rather have 50 good cases running daily than
    a big set nobody runs.

2. **When can you trust a model as a judge?**
    When you've checked it against people on your data. Label 100 to 200 outputs, run the judge,
    and look at Cohen's kappa rather than raw agreement, since raw agreement looks great when most
    outputs pass. Also check which way it errs: missing real failures is the dangerous direction.
    The judge prompt should test one specific thing with a yes/no answer, with the reference or
    source passages included. And it needs recalibrating when you change its model or prompt.

3. **What biases do judges have, and how do you deal with them?**
    Position bias in pairwise comparisons, so you run both orders and only count wins that hold in
    both. Length bias, so you say length doesn't matter and check whether score tracks length.
    Self-preference for their own model family, so use a different family or check with people.
    And leniency toward confident wrong answers, which giving it the reference mostly fixes.

4. **The new prompt scores 82% and the old one 79% on 150 cases. Ship it?**
    Not on that number alone. At 150 cases the interval on each score is about ±6 points. I'd run
    a paired comparison on the same cases and look at the interval on the difference, or McNemar's
    test on the cases where they disagree. Then I'd read those disagreements, because ten cases
    where the new prompt fixed real problems is a better reason to ship than a p-value. I'd also
    check cost, latency and whether any important slice got worse.

5. **How do you evaluate a RAG system?**
    Separately for retrieval and generation. Retrieval needs labelled relevant passages per
    question, then recall@k and a ranking metric like MRR. Generation gets faithfulness (is every
    claim supported by the passages), correctness against a reference, citation accuracy, and
    whether it says "I don't know" on questions the data can't answer. If retrieval recall is low,
    no prompt fixes it, so that split tells me where to work.

6. **How do you evaluate an agent?**
    Mostly by the end state in a sandbox: did the ticket get updated, do the tests pass. On top of
    that, check the trajectory loosely, meaning no forbidden actions, required steps present, no
    loops, rather than demanding one exact path. Track steps, cost and time too. And run each task
    several times, because agents are inconsistent; pass^k, the chance all k tries succeed, shows
    reliability in a way a single run can't.

7. **What's the difference between pass@k and pass^k?**
    pass@k is the chance at least one of k tries succeeds, which fits when something picks the best
    try, like unit tests for generated code. pass^k is the chance all k succeed, which fits anything
    users hit repeatedly. A task that works 60% of the time has pass@3 near 97% but pass^3 of
    about 17%, which is the number a customer actually experiences.

8. **Why not just use BLEU or ROUGE?**
    They count word overlap with a reference. For open-ended answers there are many good wordings,
    and a fluent answer with one wrong number can score higher than a correct answer phrased
    differently. They're fine for watching trends in translation, but for most LLM products I'd use
    exact checks where possible and a calibrated judge elsewhere.

9. **Your offline eval says the new version is better, but production metrics got worse. Why?**
    Usually the eval set has drifted from real traffic, or it was tuned against so often that the
    prompt fits it. Sometimes the grader rewards something users don't value, like long answers, or
    the change hurt latency enough to matter. I'd pull a sample of production cases where things
    got worse, read them, and add them to the set, and keep a held-out split I don't tune on.

10. **How do you use synthetic data in evals without fooling yourself?**
    It's useful for coverage: rare topics, languages, edge cases, adversarial inputs. But generated
    questions tend to repeat the document's wording, which makes retrieval look better than it is.
    I'd check a sample by hand, keep synthetic cases tagged so I can report them separately, and
    make sure real traffic is the bulk of what I make decisions on.

11. **How do you evaluate a multi-turn chatbot?**
    Single questions miss most failures, so I replay recorded conversations up to a point and grade
    the next reply, and use a simulated user, a model with a goal and a persona, to run whole
    conversations. Grade whether the goal was met, whether policy was followed and whether it kept
    context. Simulated users are too polite, so I'd write impatient, confused and adversarial
    personas on purpose.

12. **How do evals fit into continuous integration?**
    A fast smoke set runs on every pull request and blocks the merge on regressions: format checks,
    known-good cases, safety cases. The full set with judges runs nightly or before release, since
    it costs more. Every run stores its outputs, so I can diff two runs case by case instead of
    only comparing averages. Model upgrades go through the same suite before switching over.

---

## 11. References

- [Evaluating Large Language Models Trained on Code](https://arxiv.org/abs/2107.03374), Chen et
  al. 2021. Introduces the unbiased pass@k estimator.
- [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640), Miller 2024. Standard errors,
  paired comparisons and clustering for model evals.
- [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685),
  Zheng et al. 2023. Judge agreement with people, and position, length and self-preference bias.
- [Large Language Models are not Fair Evaluators](https://arxiv.org/abs/2305.17926), Wang et al.
  2023. Position bias in pairwise judging.
- [G-Eval](https://arxiv.org/abs/2303.16634), Liu et al. 2023. Judging with a rubric and reasoning
  steps.
- [Chatbot Arena](https://arxiv.org/abs/2403.04132), Chiang et al. 2024. Pairwise human preference
  at scale.
- [τ-bench](https://arxiv.org/abs/2406.12045), Yao et al. 2024. Tool-using agent benchmark that
  introduced pass^k.
- [Ragas](https://arxiv.org/abs/2309.15217), Es et al. 2023, and the
  [Ragas docs](https://docs.ragas.io/en/stable/). RAG metrics.
- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents),
  Anthropic engineering blog.
- [Define success criteria and build evaluations](https://docs.claude.com/en/docs/test-and-evaluate/develop-tests),
  Claude docs.
- [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/), Hamel Husain. Error analysis
  first, then graders.
- Frameworks: [Inspect](https://inspect.aisi.org.uk/), [promptfoo](https://www.promptfoo.dev/docs/intro/),
  [DeepEval](https://github.com/confident-ai/deepeval), [OpenAI Evals](https://github.com/openai/evals),
  [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation).
- Benchmarks: [HELM](https://crfm.stanford.edu/helm/), [SWE-bench](https://www.swebench.com/).
- Statistics: [Cohen's kappa](https://en.wikipedia.org/wiki/Cohen%27s_kappa),
  [McNemar's test](https://en.wikipedia.org/wiki/McNemar%27s_test).

---

## 12. Glossary

| Term | Meaning |
|---|---|
| A/B test | Sending part of live traffic to a new version and comparing outcomes |
| BLEU, ROUGE | Scores based on word overlap with a reference text |
| Bootstrap | Estimating uncertainty by resampling the cases with replacement many times |
| Capability eval | An eval of something the system can't yet do reliably; starts with a low pass rate |
| CI | Continuous integration: automatic checks on every code change |
| Cohen's kappa | Agreement between two labellers after removing the agreement expected by chance; 1 is perfect, 0 is chance |
| Contamination | Benchmark questions that appeared in a model's training data |
| Error analysis | Reading outputs and grouping how they fail, before choosing metrics |
| F1 | Harmonic mean of precision and recall |
| Faithfulness | Whether every claim in an answer is supported by the given sources |
| Grader | Whatever decides if an output is good: code, a model, or a person |
| Judge | A model used as a grader |
| LLM | Large language model |
| McNemar's test | A test for paired yes/no outcomes that uses only the cases where the two versions disagree |
| MRR | Mean reciprocal rank: average of 1 / (rank of the first relevant result) |
| nDCG | Normalised discounted cumulative gain: a ranking score that rewards relevant results near the top |
| pass@k | Chance that at least one of k tries succeeds |
| pass^k | Chance that all k tries succeed |
| Precision | Share of items flagged positive that really are |
| RAG | Retrieval-augmented generation: search your documents, then answer from them |
| Recall | Share of real positives that were found |
| Recall@k | Share of questions where a relevant passage is in the top k results |
| Regression eval | An eval of things that already work, to catch breakage; should pass near 100% |
| Rubric | Written criteria a grader applies, ideally with pass and fail examples |
| Shadow mode | Running a new version on live traffic without showing its output to users |
| Standard error | The typical size of the error in an estimate from a sample |
| Trajectory | The sequence of steps and tool calls an agent took |
