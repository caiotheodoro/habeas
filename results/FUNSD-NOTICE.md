# FUNSD derived-data notice

The files matching `results/funsd-kv-*` are derived from FUNSD (Jaume, Ekenel
and Thiran, ICDAR-OST 2019). They inherit the dataset authors' terms:
**non-commercial research and educational use**. Do not reuse these rows
commercially. This notice is a disclosure surface, not legal advice and not a
maintainer decision about future minimization.

The row-level files contain short reader answer or model completion strings
read from public scanned business forms. Personal-looking names and
contact-shaped strings, including telephone-shaped values, may be present.
They are evidence artifacts only: do not use them to contact, identify,
profile, or make a decision about any person.

The raw strings are retained so independent reviewers can replay exact-match
and ANLS scoring of the committed rows. They were **not** redacted or
transformed in this lane because changing them would change the evidence
object and its replay properties. Whether future evidence should use a
minimized format is a maintainer/legal/data-use decision, not something this
notice decides.

`results/funsd-derived-privacy.json` is the deterministic privacy-surface
artifact. It records file hashes, row and payload counts, scanner/provenance
classes, and a digest of the contact-pattern version. It does not republish
matched strings. Its scan is a tripwire, not proof: names, postal addresses,
signatures, and other personal data are not reliably detectable by the regex
scanner, a zero count is not proof of absence, and a nonzero count is not
proof that a value identifies or contacts a person.

No FUNSD page image, annotation file, archive, or gold answer file is
committed here. The pinned archive hash and reproduction path are documented
in `docs/FUNSD.md`; `make funsd-check` is the scoring replay path. These
FUNSD rows are not I-9 evidence and do not validate the synthetic I-9 oracle.

From the repository root, the surface artifact is checked without the corpus
or a model by:

```sh
PYTHONPATH=forge/src:model/src uv run --frozen --extra dev --project forge \
  python -m habeas_model.funsd_privacy --check results/funsd-derived-privacy.json
```
