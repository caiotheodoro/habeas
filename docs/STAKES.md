# Stakes for the employer's I-9 reviewer

The user is the employer's I-9 reviewer: the person who accepts, corrects or escalates each flag before inspection preparation or sign-off. `docs/COMPLIANCE.md` requires qualified human review before action; this document prices what that user loses when an arm is wrong. It is not legal advice.

## Generated stakes block

<!-- stakes:begin -->
- User: the employer's I-9 reviewer, who accepts, corrects or escalates each flag before sign-off.
- Assumed review time is 15 minutes per form in the central sweep row; it is not measured.
- A missed form carries an upper-bound paperwork exposure of $288 to $2,861 per individual; a false flag acted on carries $236 to $2,364 per individual.
- Break-even at 15 minutes is 31.55 unreviewed forms per missed form at the lowest paperwork penalty.
- S1: supported; S2: supported; S3: supported (descriptive, not held out).
<!-- stakes:end -->

## Formulas

Each form is one individual, the penalty unit. Per arm, from strict per-task rows:

| Count | Definition |
|---|---|
| `missed_forms` | `total > 0` and `verdict_correct == 0` |
| `partly_missed_forms` | `total > 0`, `verdict_correct == 1`, and `caught < total` |
| `false_flag_forms` | `total == 0` and `verdict_correct == 0` |
| `flagged_forms` | forms the arm sends to review |

Let `m` be assumed reviewer minutes per form, `w` = 36.51 dollars/hour, and `[P_lo, P_hi]` = [288, 2861] dollars.

- `review_cost = flagged_forms × m/60 × w`
- R2 (re-reads the whole flagged form): `penalty_exposure = missed_forms × [P_lo, P_hi]`
- R1 (checks only flagged items): `penalty_exposure = (missed_forms + partly_missed_forms) × [P_lo, P_hi]`
- `documentary_exposure = false_flag_forms × q × [236, 2364]`
- The floor is reading every form: `n × m/60 × w`, with zero exposure under the explicit assumption that a human catches every violation on a form read. That assumption flatters the floor.
- Decision quantity: `cost(arm) − cost(always_flag)` per 100 forms.
- Break-even: `P_lo / (m/60 × w)` unreviewed forms per missed form.

## Sources

| Input | Value | Source | Accessed |
|---|---|---|---|
| Paperwork penalty, 8 U.S.C. 1324a(e)(5), per individual, assessed after 2025-07-03 | $288 to $2,861 | 28 CFR 85.5, https://www.law.cornell.edu/cfr/text/28/85.5 (90 FR 29447, July 3, 2025) | 2026-12-09 |
| Unfair documentary practices, 8 U.S.C. 1324b(g)(2)(B)(iv), per individual, assessed after 2025-07-03 | $236 to $2,364 | 28 CFR 85.5, https://www.law.cornell.edu/cfr/text/28/85.5 | 2026-12-09 |
| Statutory base and factors, 1324a(e)(5) | not less than $100 and not more than $1,000 for each individual, weighed by statutory factors | https://www.law.cornell.edu/uscode/text/8/1324a | 2026-12-09 |
| Good-faith defence, 1324a(b)(6) | technical or procedural failures can be excused after notice and a cure period of not less than 10 business days | https://www.law.cornell.edu/uscode/text/8/1324a | 2026-12-09 |
| Reviewer wage | $36.51 per hour, median for human resources specialists, May 2025 | https://www.bls.gov/ooh/business-and-financial/human-resources-specialists.htm | 2026-12-09 |

These are owner-supplied source constants. The stopped legal-authority lane was not reopened, no authority was recrawled, and no independent legal interpretation is added here.

## Assumptions

- **Assumed:** reviewer minutes per reviewed form are swept at 5, 15 and 30. They are not measured.
- **Assumed:** probability that a reviewer acts on a false flag by asking for more or different documents is swept at 0.1, 0.5 and 1.0.
- **Assumed:** inspection probability is 1.0, so every dollar figure is an upper bound conditional on inspection.
- **Assumed:** a human reviewer catches every violation on a form read. This flatters the review-every-form floor.
- **Assumed:** the fixed verifier severity map classifies COMBINATION_INVALID, DOC_INVALID, DOC_EXPIRED, REVERIFICATION and REMOTE_EXAM_INVALID as the high-severity substantive subset. This classification is not validated by practitioner review. For a partial miss, scorer rows do not allocate weight across individual violation instances; `high_severity_types_only` conservatively counts a partial miss on any form containing a high-severity type, so it can overstate but not hide that subset's exposure.
- The (b)(6) cure defence means paperwork figures are upper bounds, especially for technical or procedural failures.

## What is not priced

The employee's delayed start, discrimination harm beyond the civil penalty, employer time outside review, holidays the oracle does not count, and over-documentation that the oracle does not detect are not priced. Golden is a development set and seed 1009 is spent; both tables are descriptive, never held-out stakes.
