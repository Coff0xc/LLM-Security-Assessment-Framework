# Annotation span completeness diagnostic

`span_coverage.py` measures how much of each reviewer-annotated literal's original character interval is covered by the actual FORGEDAN `inspect_content` findings. It complements the stable quality report's case-level decisions, category labels and exact-substring disclosure counts. A partially removed value can no longer appear as its original exact substring while leaving some of its original characters available. The completeness measurement identifies that distinction.

For pinned offline GLiNER2 model evaluations, confidence calibration, actual inference replay, and category-level fusion with Horizon, see the [model research and reproducibility guide](GLINER2.md).

## Run a frozen implementation

Use a labeled JSON quality corpus with `protected_literals` and the content policy under evaluation. Pass the local source root containing the selected `forgedan/protection/content.py`. The default implementation root is this repository. The command also accepts a separately archived package root, allowing the same diagnostic to run against frozen source and model versions. For semantic-model policies, configure the verified local model directory and pinned runtime as described in the [semantic deployment guide](../../docs/protection-semantic.md).

```powershell
$env:FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR = (Resolve-Path .\dist\semantic-horizon-small-v1.1).Path
python research/protection/span_coverage.py dist/flywheel/round4-1.5.0/independent-hybrid-corpus.json `
  --implementation-root dist/flywheel/round4-1.5.0/candidate-package `
  --out dist/flywheel/round4-1.5.0/independent-hybrid-span-coverage.json
```

For the rules-only policy use the frozen rules corpus `dist/flywheel/next-holdout/corpus.json` with the same archived package root. The output binds the exact file bytes, canonical corpus, normalized policy, selected implementation, evaluator source, and the semantic model pins and backend source when configured. Rerun against the same artifacts and compare `report_sha256` to verify deterministic reproduction.

## Measurements

Add `--require-complete-release` to the diagnostic command to enforce zero uncovered annotated source characters in cases that return a release string. The command writes its report before returning a failing exit status, including when the corpus has no annotated occurrences. The existing case-level quality and paired regression gates still apply. CI now runs both checks on the frozen regression datasets.

添加 `--require-complete-release` 可验证所有返回放行文本的样本中，标注敏感值的原始字符是否被完整覆盖。无标注或存在未覆盖字符时，命令先保存报告，再返回失败状态。CI 同时保留原有案例级质量门禁和配对回归门禁。

Each aggregate has three partitions (`all`, `released`, and `withheld`). `released` contains cases whose `release_text` is a string; `withheld` contains cases returning `None`, including hold and block decisions. Each partition reports the union coverage of original finding offsets, regardless of category or release status.

| Field | Meaning |
|---|---|
| `annotation_occurrences` | Every exact occurrence of each distinct nonempty annotated literal, including overlapping occurrences. |
| `annotation_characters` | Sum of original Python character lengths across those occurrences. |
| `full_occurrences` | Every character of an occurrence is within one or more findings. |
| `partial_occurrences` | Some characters of an occurrence are covered by findings. |
| `absent_occurrences` | No characters of an occurrence are covered by findings. |
| `covered_characters` | Finding union intersection summed across annotation occurrences. |
| `uncovered_characters` | Original annotation characters outside that union, independent of the release decision. |
| `released_uncovered_characters` | Uncovered annotation characters only in cases supplying a release string. |
| `withheld_characters` | All original annotation characters in cases supplying no release string. |

The same counts are grouped by language and by expected-kind set. The existing corpus format assigns categories to a case and supplies literal annotations separately, so mixed-category cases are grouped together without inferring a category for each literal. Nested or overlapping literal annotations contribute separately; overlapping detector findings contribute once within each occurrence.

A withheld case can have incomplete detection coverage while releasing no characters. The result preserves both measurements. Character counts describe exact source positions of supplied annotations and do not measure all privacy transformations, infer semantic disclosure, quantify unintended masking of unannotated clean content, or certify anonymization. They also depend on annotation boundaries and independence of the supplied evaluation data. Keep using the existing release gate and review privacy and task utility together.

The JSON aggregate omits original text, literal annotations, case IDs and per-case evidence. Retain the original labeled corpus in its authorized research workspace for replay. The report hash is an integrity fingerprint, with provenance provided by separately retained trusted implementation, runtime and corpus assets.

Run the focused diagnostic checks with the repository Python environment.

```sh
python -m pytest -q research/protection/test_span_coverage.py
```
