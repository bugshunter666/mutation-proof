# mutation-proof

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
- **Matches inside string literals are skipped.** Changing text inside a message
  or a docstring cannot change behaviour, and counting it as a survivor would
  make the score look worse than the tests are.

## Current numbers

Measured on 2026-12-20, on the code at that commit.

| project | mutants | killed | score | note |
|---|---|---|---|---|
| csvref | 7 | 7 | 100% | after the fix below |
| gitwhy | 30 | 16 | 53% | |
| schedaudit | 12 | 6 | 50% | |
| unseen | 22 | 8 | 36% | |
| sigcheck | 31 | 11 | 36% | |

These are not good enough to brag about, and that is the point of publishing
them. A tool whose tests kill a third of its mutants has tests that mostly
prove the code runs, not that it is right.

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
