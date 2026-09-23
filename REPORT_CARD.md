# Engineering Report Card

Audit date: 2026-09-23  
Audited commit: `b68aa814ea04ca2ed09af387b8939176c0c642b2`  
Prototype value: **6/10**  
Engineering readiness: **3/10**  
Confidence: **High**

## Overall assessment

This is a compact, readable hypothesis generator. Its current headline result is not yet a defensible market-pricing conclusion: the reported “Value%” is a rank-gap ratio over a filtered intersection, not a percentage price discount. A clean checkout also lacks the input needed to reproduce the analysis.

This score describes the audited snapshot, not who or which tool authored a line.

## Strengths

- Small, legible implementation with a clear command-line presentation.
- Missing data fails closed with a useful message rather than silently fabricating results.
- The scope is appropriately narrow for exploratory analysis.

## Findings and required improvements

### DARB-001 — Redefine or rename the “Value%” metric

- Priority: **P1**
- Audit severity: **High — methodology/correctness**
- Status: **Open**
- Owner: **Unassigned**
- Dependency: **None identified**
- Target: **Unscheduled**
- Evidence: `arb.py:100-134`, `arb.py:225-264`, `README.md:5-7`, `README.md:35-41`
- Finding: The implementation ranks the intersection of the two inputs, filters on Sleeper ADP, and calculates `(adp_rank - tep_rank) / tep_rank`. That ratio is highly sensitive to the denominator near rank 1 and is not a market-price percentage discount. The README and position summaries nevertheless interpret it as “underpriced,” “overpriced,” and a discount.
- Impact: Readers can mistake a relative rank displacement for an economic price difference and draw stronger position-level conclusions than the statistic supports.
- Acceptance criteria:
  - Rename the existing statistic to an accurate term such as `relative_rank_gap`, or replace it with a documented value/price comparison whose units justify “discount.”
  - Document the filtered universe, tie behavior, direction, denominator, and known bias.
  - Remove or qualify market conclusions that are not supported by the chosen metric.
  - Add fixed-fixture tests for rank 1, ties, filtered players, and representative position summaries.
- Verification:
  - Run the analysis against a committed synthetic fixture with hand-calculated expected values.
  - Confirm the README terminology exactly matches the output label and formula.
  - Independently reproduce each position summary from the fixture.

### DARB-002 — Make a clean checkout reproducible

- Priority: **P2**
- Audit severity: **Medium — reproducibility**
- Status: **Open**
- Owner: **Unassigned**
- Dependency: **A non-sensitive, redistributable input fixture or documented source build**
- Target: **Unscheduled**
- Evidence: `arb.py:80-95`, `README.md:52-58`
- Finding: The program searches sibling/workspace locations or the current directory for `players.json`, but the repository contains neither a versioned input fixture nor a machine-readable schema. It also has no dependency manifest/lock, automated tests, CI, or repository license.
- Impact: A reviewer cannot reproduce the published output or distinguish data changes from code changes using only this checkout.
- Acceptance criteria:
  - Commit a small non-sensitive fixture and a schema, or provide a documented, checksummed fetch/build step for the full input.
  - Record source, retrieval date, transformation version, and input hash in generated output.
  - Add a supported Python version, dependency manifest where needed, automated tests, and clean-checkout CI.
  - Add an appropriate license before redistribution if redistribution is intended.
- Verification:
  - On a clean clone with no sibling repositories or user-home state, execute the documented setup and reproduce a deterministic fixture result.
  - Run the test suite in CI and compare the recorded input/output hashes across two runs.

### DARB-003 — Validate input shape and command-line edge cases

- Priority: **P2**
- Audit severity: **Medium — reliability**
- Status: **Open**
- Owner: **Unassigned**
- Dependency: **None identified**
- Target: **Unscheduled**
- Evidence: `arb.py:93-95`, `arb.py:117-118`, `arb.py:303-312`
- Finding: Valid-but-unexpected JSON shapes, non-string timestamps, invalid `--round` values, and a zero-team configuration can reach uncaught attribute, formatting, division, or modulo failures.
- Impact: Ordinary input/configuration mistakes terminate the program with implementation-level exceptions instead of actionable validation errors.
- Acceptance criteria:
  - Validate the top-level JSON shape and every required field before analysis.
  - Parse `--round` into a constrained type and reject invalid or out-of-range values.
  - Reject zero/negative team counts and other invalid league settings before arithmetic.
  - Handle absent or non-string timestamps explicitly.
  - Add negative tests for each rejected input and assert a nonzero exit with a safe, actionable error.
- Verification:
  - Run a parameterized malformed-input test matrix.
  - Confirm no traceback is emitted for anticipated user/data errors and valid input behavior is unchanged.

## Evaluation rules

- `P0` blocks release or sensitive use; `P1` is a high-impact correctness/security fix; `P2` is a material reliability/reproducibility fix; `P3` is polish.
- A finding remains **Open** until its acceptance criteria pass on a clean checkout. Allowed states are `Open`, `In progress`, `Verified fixed`, `Accepted risk`, and `Not applicable`.
- Closure evidence must include the fixing commit, the exact verification command, and its result. Tests must fail against the original defect where practical and pass after the fix.
- Do not close a finding by weakening assertions, changing documentation alone when behavior is wrong, or relying on uncommitted/user-home state.
- Re-score PV/ER only in a new evaluation pass. Fixing an item does not automatically change the historical score above.

## Release gate

Treat output as exploratory until **DARB-001** is fixed. Do not present it as reproducible research until **DARB-002** and **DARB-003** are also verified.
