# Related work

This map uses only the owner-opened source inputs supplied on 2026-12-09. “Template” means different things in different rows: VRDU and DocILE mean document layouts, habeas's structural template is a set of injected-violation fields, and the replication below uses a printed-label-set signature on FUNSD.

Measured replication: the exact printed-label-set signature finds 0 of 50 FUNSD test forms replicated in train (0.000 [0.000, 0.071]); the near arm at Jaccard 0.8 finds 2 of 50 (0.040 [0.005, 0.137]). Laatiri et al. report 16% for FUNSD. Because the exact arm's interval does not contain 0.16, this repository does not reproduce that figure under its signature; the definitions differ or the abstract figure is not comparable. The full paper's exact definition is `not opened`, so the paper-definition arm is `not run`; only the owner-supplied abstract rates are inputs.

SROIE is `not run`: no lawful local corpus was supplied, and this campaign lane does not acquire a new external corpus or make a terms decision. The artifact carries the schema-correct reason rather than an invented rate.

## Map

| Source | What it measures | Labels and who wrote them | Licence where stated | One line relative to habeas |
|---|---|---|---|---|
| FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents. Jaume et al., 2019 | Entity labels and links on 199 scanned forms | FUNSD's human annotators | Not stated in the owner-supplied row; repo records non-commercial terms in `docs/FUNSD.md` | F-KV's corpus. habeas adds a form-paired protocol with text-only and wrong/blank-page controls (`results/funsd-kv-study.json`). |
| CORD: A Consolidated Receipt Dataset for Post-OCR Parsing. Park et al., 2019 | Post-OCR receipt parsing, 1,000 receipts split 800/100/100 | Dataset authors | CC BY 4.0 in the owner-supplied row | A KIE set habeas does not use. Its licence allows derived counts. |
| ICDAR2019 Competition on Scanned Receipt OCR and Information Extraction (SROIE). Huang et al. | Receipt OCR and information extraction, 1,000 receipts and three tasks | Competition organizers | Not stated in the owner-supplied row | The second set for the replication, because Laatiri et al. report a rate on it. |
| Kleister. Stanisławek et al., 2021 | Key information extraction in long documents: charity (2,788 reports) and NDA (540) | Dataset authors | Not stated in the owner-supplied row | Long-document KIE. No rules oracle. |
| VRDU. Wang et al., 2022 (KDD 2023) | Visually-rich document understanding in STL, MTL and UTL settings, scored with F1 | Dataset authors | Not stated in the owner-supplied row | Template-disjoint evaluation predates habeas. habeas adds the mutated-literal test. |
| DocILE. Šimsa et al., 2023 | Document information localization and extraction, 6.7k documents and 55 classes, zero/few-shot layouts | Dataset authors | Code MIT; dataset licence not stated on the repo in the owner-supplied row | Layout-held-out evaluation predates habeas. |
| DocVQA. Mathew et al., 2020 (WACV 2021) | 50,000 questions on 12,000+ document images; human score 94.36% | Dataset authors | Not stated in the owner-supplied row | The question-answering framing F-KV's prompt borrows. |
| DUE Benchmark. Borchmann et al., 2021 | A suite of document-understanding tasks | Benchmark authors | Not stated in the owner-supplied row | Context for the map. |
| Document AI: Benchmarks, Models and Applications. Cui et al., 2021 | Survey of benchmarks, models and applications | Survey authors | Not applicable | Lineage of the benchmarks and models above. |
| Scene Text Visual Question Answering. Biten et al., 2019 | Scene-text VQA; the opened page proposes a new evaluation metric but does not name it ANLS | Dataset authors | Not stated in the owner-supplied row | Cited only as a scene-text VQA benchmark. ANLS's origin is not asserted here. |
| Information Redundancy and Biases in Public Document Information Extraction Benchmarks. Laatiri et al., 2023 | Template replication in public KIE sets: 75% in SROIE test and 16% in FUNSD | Authors' measurements | Not applicable | The closest prior work to habeas's contamination finding. habeas replicates it; it does not claim it. |
| Revising FUNSD dataset for key-value detection in document images. Vu & Nguyen, 2020 | A revision of FUNSD's annotations, by its title | Dataset revisers | Not stated in the owner-supplied row | Already named in the F-KV limits. |
| Shortcut Learning in Deep Neural Networks. Geirhos et al., 2020 | Position paper on shortcut learning | Not applicable | Not applicable | Frames the regex ceiling and token tree as shortcuts. |
| Annotation Artifacts in Natural Language Inference Data. Gururangan et al., 2018 | Hypothesis-only baselines around 67% on SNLI and 53% on MultiNLI | Dataset analysers | Not applicable | Closest analogue of habeas's no-model floor. |
| What is the value of templates? Zmigrod et al., 2024 | Prompt templates for extraction | Not applicable | Not applicable | A different sense of “template”; it says nothing on train/test overlap. |
| LayoutLMv3. Huang et al., 2022 | Document-AI pretraining; FUNSD fine-tune reports F1 90.59 on token classification | Model authors/fine-tune authors | Base and FUNSD checkpoints CC BY-NC-SA 4.0 in the owner-supplied row | Comparator 2 in the bounded F-KV 2.0 head-to-head; any I9-IMG head-to-head remains not run. |
| Donut. Kim et al., 2021 (ECCV 2022) | OCR-free document understanding; DocVQA and CORD fine-tunes | Model authors | Code MIT; named checkpoints MIT in the owner-supplied row | Comparator 1 in the bounded F-KV 2.0 head-to-head; any I9-IMG head-to-head remains not run. |
| RVL-CDIP | 400,000 images in 16 classes, a subset of IIT-CDIP Test Collection 1.0 | Dataset authors | Not stated in the owner-supplied row | FUNSD's pages come from RVL-CDIP; a model pretrained on IIT-CDIP may have seen them. |
| SmolVLM. Marafioti et al., 2025 | Small multimodal model | Model authors | Not stated in the owner-supplied row | The model already in F-KV and I9-IMG. |
| Qwen2.5-VL-7B-Instruct model card | Open vision-language model; card reports DocVQA 95.7 | Model authors | apache-2.0 in the owner-supplied row | A stronger open VLM arm in the later I9-IMG head-to-head. |
| Catala. Merigoux et al., 2021 | A programming language for the law | Not applicable | Not applicable | Rules-as-code predates habeas. `verify()` is a small Python oracle, not a language. |
| LegalBench. Guha et al., 2023 | 162 legal-reasoning tasks across six reasoning types | Built by legal professionals | Not stated in the owner-supplied row | Its labels come from professionals. Every habeas label comes from `verify()`; practitioner review is separately blocked. |
| Handbook for Employers M-274. USCIS | Rule text for employers | USCIS | Government publication | The oracle's source, together with 8 CFR 274a.2. |
| What is E-Verify. DHS | Compares Form I-9 information with DHS and SSA records | DHS | Government publication | A different job. habeas checks paperwork completeness and timing, not records. |

The I-9 workflow products named in the README remain “not surveyed”; no public product pages were opened as inputs for this document, and no feature is described from memory.

## Predates / adds

| Item | Predates habeas | habeas adds | Evidence |
|---|---|---|---|
| Field reading on real scanned forms | FUNSD; ANLS, used as the document-VQA convention (`docs/DECISIONS.md`) | A form-paired protocol with a text-only floor and wrong- and blank-page controls | `results/funsd-kv-study.json` → `arms`, `vlm`, `contrasts` |
| Unseen-template evaluation | VRDU UTL; DocILE zero- and few-shot layouts | A label-preserving mutated set. A learner that is perfect on template-disjoint tasks drops on it | `results/floors-golden-seed777.json` → `leakage_harness.arms.token_tree.G_disjoint`, `G_M5` |
| Template replication in public KIE sets | Laatiri et al. 2023 | A replication with a label-set signature | `results/prior-benchmark-overlap.json` → `funsd`, `agreement` |
| Shortcut floors | Gururangan et al. 2018; Geirhos et al. 2020 | A regex plus oracle floor that solves the repo's own text channel | `results/floors-golden-seed777.json` → `arms.prompt_text_to_oracle` |
| Audit-level scoring | KIE metrics score fields (F1, ANLS) | Exact violation-instance multisets through a cited oracle, on top of field reading | `results/i9-image-corrected-analysis.json` → `corrected_arms.*.exact_instance_multiset` beside `results/i9-image-study.json` → `arms.vlm.field_match_filled` |
| Seeded generator with an oracle gate | The recipe is from an earlier project of the same owner (`docs/methodology.md`) | The Form I-9 instantiation, with a citation per violation type | `results/data-manifest.json` → `files`; `forge/src/habeas_forge/verify.py` |
| Rules as code | Catala | Nothing new as a method | — |

## What habeas adds

habeas adds three narrower things on top of prior document-AI work: a form-paired field-reading protocol with text-only and wrong/blank-page controls (`results/funsd-kv-study.json`); a label-preserving mutation that exposes literal memorisation missed by a template-disjoint split (`results/floors-golden-seed777.json`); and audit-level exact violation-instance scoring through a cited rules oracle (`results/i9-image-corrected-analysis.json`). It does not add rules-as-code as a method, professional legal labels, or a demonstrated advantage over prior document models.

## Comparator execution status

The bounded F-KV 2.0 same-item comparator rows for Donut-DocVQA and LayoutLMv3-FUNSD plus the fixed layout rule have been executed and replayed (`results/funsd-kv2-study.json`, `results/kie-h2h.json`). They are field-reading rows on public FUNSD scans, not broad KIE rankings and not Form I-9 evidence; the registered H3 and H4 comparator hypotheses remain missed/not supported. The owner-supplied run shapes below are retained as provenance for those bounded rows:

1. **Donut, DocVQA fine-tune** (`naver-clova-ix/donut-base-finetuned-docvqa`; code `https://github.com/clovaai/donut`; MIT). A published OCR-free document model with released weights and a permissive licence. Its question-answer interface can take the per-field questions unchanged. The owner-supplied run shape is `transformers` `DonutProcessor` and `VisionEncoderDecoderModel`, prompt `<s_docvqa><s_question>{question}</s_question><s_answer>`, then `processor.token2json(sequence)`. The answer string goes through the existing cleaning and ANLS path. The exact pinned revision is named in the committed record metadata.
2. **LayoutLMv3, FUNSD fine-tune** (`HYPJUDY/layoutlmv3-base-finetuned-funsd`; CC BY-NC-SA 4.0). It is the comparator in prior work's own terms. The owner-supplied run shape is `LayoutLMv3Processor` with `apply_ocr=False`, committed RapidOCR words/boxes normalised to 0–1000, and labels read from `model.config.id2label`. Lines labelled as answers become candidates for the existing layout rule. Weights are never vendored, and predictions carry the non-commercial notice.

No I9-IMG comparator head-to-head outcome exists in this artifact, and no large-model or frontier-model head-to-head has been executed.

## Sources

| Title | Authors or organization | Year | URL | Opened |
|---|---|---|---|---|
| FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents (arXiv:1905.13538) | Jaume et al. | 2019 | https://arxiv.org/abs/1905.13538 | 2026-12-09 |
| CORD: A Consolidated Receipt Dataset for Post-OCR Parsing | Park et al. | 2019 | https://github.com/clovaai/cord | 2026-12-09 |
| ICDAR2019 Competition on Scanned Receipt OCR and Information Extraction (arXiv:2103.10213) | Huang et al. | 2021 | https://arxiv.org/abs/2103.10213 | 2026-12-09 |
| Kleister: Key Information Extraction Datasets Involving Long Documents with Complex Layouts (arXiv:2105.05796) | Stanisławek et al. | 2021 | https://arxiv.org/abs/2105.05796 | 2026-12-09 |
| VRDU: A Benchmark for Visually-rich Document Understanding (arXiv:2211.15421) | Wang et al. | 2022 | https://arxiv.org/abs/2211.15421 | 2026-12-09 |
| Advances in document understanding | Google Research | 2023 | https://research.google/blog/advances-in-document-understanding/ | 2026-12-09 |
| DocILE Benchmark for Document Information Localization and Extraction (arXiv:2302.05658) | Šimsa et al. | 2023 | https://arxiv.org/abs/2302.05658 | 2026-12-09 |
| DocVQA: A Dataset for VQA on Document Images (arXiv:2007.00398) | Mathew et al. | 2020 | https://arxiv.org/abs/2007.00398 | 2026-12-09 |
| DUE: End-to-End Document Understanding Benchmark | Borchmann et al. | 2021 | https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/069059b7ef840f0c74a814ec9237b6ec-Abstract-round2.html | 2026-12-09 |
| Document AI: Benchmarks, Models and Applications (arXiv:2111.08609) | Cui et al. | 2021 | https://arxiv.org/abs/2111.08609 | 2026-12-09 |
| Scene Text Visual Question Answering (arXiv:1905.13648) | Biten et al. | 2019 | https://arxiv.org/abs/1905.13648 | 2026-12-09 |
| Information Redundancy and Biases in Public Document Information Extraction Benchmarks (arXiv:2304.14936) | Laatiri et al. | 2023 | https://arxiv.org/abs/2304.14936 | 2026-12-09 |
| Revising FUNSD dataset for key-value detection in document images (arXiv:2010.05322) | Vu & Nguyen | 2020 | https://arxiv.org/abs/2010.05322 | 2026-12-09 |
| Shortcut Learning in Deep Neural Networks (arXiv:2004.07780) | Geirhos et al. | 2020 | https://arxiv.org/abs/2004.07780 | 2026-12-09 |
| Annotation Artifacts in Natural Language Inference Data (arXiv:1803.02324) | Gururangan et al. | 2018 | https://arxiv.org/abs/1803.02324 | 2026-12-09 |
| What is the value of templates? (arXiv:2410.15484) | Zmigrod et al. | 2024 | https://arxiv.org/abs/2410.15484 | 2026-12-09 |
| LayoutLMv3: Pre-training for Document AI with Unified Text and Image Masking (arXiv:2204.08387) | Huang et al. | 2022 | https://arxiv.org/abs/2204.08387 | 2026-12-09 |
| LayoutLMv3 base checkpoint | Microsoft | 2022 | https://huggingface.co/microsoft/layoutlmv3-base | 2026-12-09 |
| LayoutLMv3 FUNSD fine-tune checkpoint | HYPJUDY | 2022 | https://huggingface.co/HYPJUDY/layoutlmv3-base-finetuned-funsd | 2026-12-09 |
| OCR-free Document Understanding Transformer (arXiv:2111.15664) | Kim et al. | 2021 | https://arxiv.org/abs/2111.15664 | 2026-12-09 |
| Donut code | Clova AI | 2021 | https://github.com/clovaai/donut | 2026-12-09 |
| RVL-CDIP | Adam Harley / dataset authors | undated | https://adamharley.com/rvl-cdip/ | 2026-12-09 |
| SmolVLM: Redefining small and efficient multimodal models (arXiv:2504.05299) | Marafioti et al. | 2025 | https://arxiv.org/abs/2504.05299 | 2026-12-09 |
| Qwen2.5-VL-7B-Instruct model card | Qwen | 2025 | https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct | 2026-12-09 |
| Catala: A Programming Language for the Law (arXiv:2103.03198) | Merigoux et al. | 2021 | https://arxiv.org/abs/2103.03198 | 2026-12-09 |
| LegalBench: A Collaboratively Built Benchmark for Measuring Legal Reasoning in Large Language Models (arXiv:2308.11462) | Guha et al. | 2023 | https://arxiv.org/abs/2308.11462 | 2026-12-09 |
| Handbook for Employers M-274 | USCIS | page reviewed 07/07/2026 | https://www.uscis.gov/i-9-central/form-i-9-resources/handbook-for-employers-m-274 | 2026-12-09 |
| What is E-Verify | DHS | updated 10/24/2024 | https://www.e-verify.gov/about-e-verify/what-is-e-verify | 2026-12-09 |

## Unverified leads

- Whether the scene-text VQA metric is ANLS: the opened page did not name it, so this document does not make that claim.
- DHS's penalty table at 8 CFR 280.53: not used in this document or in stakes.
