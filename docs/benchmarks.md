# Benchmarks

Benchmarks answer one question: did a change to the factory make it better? They
run the real factory on fixed specs for a small sample app, then grade the code
with hidden tests that the agents never see. Run them from this repo:

```bash
python3 benchmarks/bench.py run --ref master
```

```bash
python3 benchmarks/bench.py run
```

```bash
python3 benchmarks/bench.py report
```

The first runs the factory as it is on `master`, the second as it is in your
working tree, changes included, and the third compares them case by case. Add
`--case <id>` for one case and `--repeat 3` for several runs of each.

- **They spend real tokens.** Nothing starts them but you; CI only checks that
  the cases themselves are sound.
- **Solved** means the job finished and every hidden test passed. Agents vary
  from run to run, so repeat a case before you trust a small difference.
- To compare models, change `model:` in an agent's file and run again. Any such
  change gives the factory a new build.
- A job that stops for a person is ended there and counts as not solved, because
  nobody is there to answer.
- Results are added to `benchmarks/results.jsonl`; commit it to keep them. Each
  run's folder stays in your temporary folder, so you can read what happened.
- Agents run commands on your machine without asking, in that temporary folder.
  Pushes go to a local repo there, and a stand-in replaces `gh`.
- They need `claude`, `git`, `pytest` and Linux or macOS. The sample app is
  plain Python, so they do not measure database or web work.

A case is a folder in `benchmarks/cases/`: `spec.md`, `hidden/test_hidden.py` with
a test for each criterion, and `solution.patch`, which proves that the hidden
tests can pass.
