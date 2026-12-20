# mutation-proof

[![ci](https://github.com/bugshunter666/mutation-proof/actions/workflows/ci.yml/badge.svg)](https://github.com/bugshunter666/mutation-proof/actions/workflows/ci.yml)

A small mutation tester, and the numbers it produces for my own tools.

Coverage says a line ran. It says nothing about whether the test would notice if
that line were wrong. Mutation testing asks the harder question: change the code
in a way that should break something, run the suite, and see whether it does.

The tool is deliberately small: it copies the project, applies one textual
mutation at a time, runs the suite, and records whether the suite noticed.

```bash
python3 mutate.py --project ../csvref --package csvref
```

## What it mutates

Comparison flips (`<` ↔ `<=`, `>` ↔ `>=`, `==` ↔ `!=`), boolean returns, and
off-by-one on `+ 1` / `- 1`. Those are the mistakes that survive a test suite
written from the happy path.

Two things it refuses to do, because both inflate or deflate the number:

- **Mutants that do not parse are skipped.** A syntax error is not a killed
  mutant; counting it as one would claim coverage the tests do not have.
- **Matches inside string literals and comments are skipped.** Changing text in
  a message, a docstring or a comment cannot change behaviour, and counting it
  as a survivor would make the score look worse than the tests are. The comment
  rule was added after a survivor in `storagediff` turned out to be a `->` inside
  a comment: the tests could never have killed it, so it was deflating the score
  for a reason no test can fix.

## Current numbers

Measured on 2026-12-20, on the code at that commit.

| project | mutants | killed | score | note |
|---|---|---|---|---|
| csvref | 7 | 7 | 100% | after the fix below |
| selclash | 8 | 8 | 100% | measured on a copy with the `src/` layout flattened, code unchanged |
| selcheck | 22 | 18 | 82% | four chunks; one kill by timeout |
| storagediff | 7 | 7 | 100% | |
| abidiff | 20 | 16 | 80% | |
| claimaudit | 18 | 16 | 89% | after the fix below |
| gitwhy | 30 | 25 | 83% | after the fix below |
| schedaudit | 12 | 12 | 100% | after the fix below |
| unseen | 22 | 20 | 91% | after the fix below |
| sigcheck | 31 | 25 | 81% | after the fix below |

Scope: these ten are measured. Eleven of the Python tools are not measured yet —
deploymatch, accessmap, upgradediff, solmut, proxycheck, envwhere, logrotategen,
unitgen, tlsdoctor, trustaudit, sshwhy. They are named here rather than left out, so
the table is not read as complete.

These numbers measure the quality of the tests, not the quality of the tool.
A low score does not mean the tool is broken; it means the tests would not have
noticed if it were. That is why they are published: the number is the to-do
list, and it goes up when the tests get better, not when the tool changes.

`selcheck` is measured in four chunks with `--skip` and `--limit`, because its
50-test suite with a pure-Python keccak does not finish in one session. Its 48
candidate sites include 26 type annotations whose `->` becomes a syntax error
when mutated; those are skipped, which leaves 22 mutants. One of the kills is a
mutant that hung the suite and was stopped by the per-mutant timeout, and it is
counted separately in the results file.

`evm-invariant-harness` is Solidity, and this tool mutates Python only.

## What the weak numbers turned into

Two of the scores above were raised by writing tests, not by changing the tools.

**sigcheck, 35% -> 81%.** The survivors were all in the source scanner: the
comment and string stripper, the brace scanner that finds function bodies, and
the typehash matcher. The existing tests only ever exercised them through the
CLI, so a mutant that stripped a comment differently, or ended a function body
one character early, still produced a plausible report. The fix was to call
those functions directly and assert exact output: the stripped text, the line
count, the body of a function with nested braces, and the typehash that wins
when two candidates score the same.

**unseen, 36% -> 91%.** The survivors were every range end and every truncation
column. The suites caught an invisible character in the middle of a range but
never the first or last value of it, and never the exact column where the
context string starts or stops trimming. Off-by-one is the bug that tool
reports, so the edges now have their own tests.

**gitwhy, 53% -> 83%.** The survivors were the ignore-file origin logic (which
file decided it, when a global ignore file and a repository exclude file both
exist), the pattern forms that must never match (a comment, a negation, an
empty pattern), the line number of the rule that won, sparse checkout, and the
confidence line in the output.

**schedaudit, 50% -> 100%.** The survivors were the `sh -c "..."` unwrap with an
empty quoted command, a timer whose unit is failed, and the split between
problems and notices in both the text and the JSON output.

**claimaudit, 61% -> 89%.** The survivors were status boundaries (a 400 that was
never requested), a 404 reached with an expectation set, a 429 on the GET that
follows a refused HEAD, the redirect note, and the dispatch that sends an address
claim to the chain checker.

Survivors are left on purpose and are named in the results files:

- `unseen/scan.py:120`, `ord(char) > 0xFFFF`: every character that reaches that
  branch is a tag character, and all of them are above `0xFFFF`, so `>` and `>=`
  cannot differ for any input the tool can see. An equivalent mutant cannot be
  killed by a test.
- `unseen/cli.py:59` and `sigcheck.py:105`: the same shape, a comparison whose
  two sides can never be equal in practice.

Reporting them as survivors rather than deleting them keeps the denominator
honest.

## The csvref case

The first run scored **55%** (11 of 20). The survivors were all one shape: the
caps on how many example rows a finding prints, and whether `--samples 0` is a
usage error. Nothing tested them, so the numbers could be wrong and the suite
stayed green.

One test that asserts the exact caps (`samples=1` prints one row; a duplicate
key lists four row numbers) and one that asserts `--samples 0` exits 1, not 3,
took it to **100%** (7 of 7 after the string-literal filter).

That is the whole method: measure, look at the survivors, write the test that
would have caught them, measure again.

## Why publish the weak numbers

Because the alternative is a badge that says "tests: passing" and means nothing.
A mutation score is falsifiable: anyone can clone the repo, run this script, and
get the same number or catch me inflating it.

## Limits

- Textual mutation, not AST mutation. It will miss mutations that need structure
  (reordering, replacing a call) and it can produce equivalent mutants.
- It runs the whole suite per mutant, so it is slow on big projects; `--limit`
  keeps a first pass cheap.
- A killed mutant proves the tests noticed *something*. It does not prove the
  assertion was the right one.

## License

MIT
