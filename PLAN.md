# Plan

## Architecture

    creative -> sign  -> labelled file + C2PA manifest + signed local record + fingerprint
    file     -> stress-> copies after each export step
    file     -> check -> label (pixels) | metadata (C2PA + record) | fingerprint -> rules -> verdict
    file     -> fix   -> matched record -> new label where needed -> signed again

| Module | Job |
|---|---|
| `adlabel/text.py` | Shape Hindi and English with HarfBuzz and draw glyph outlines |
| `adlabel/label.py` | Label wording, size, plate, placement |
| `adlabel/legible.py` | Find the label and measure whether it can be read |
| `adlabel/fingerprint.py` | Local features, geometric fit, then block-by-block comparison |
| `adlabel/provenance.py` | Local keys, C2PA write and read, no network |
| `adlabel/store.py` | Signed records and receipts on disk |
| `adlabel/rules.py` + `data/rules-india.toml` | Official requirement to check, or "a person must decide" |
| `adlabel/stress.py` | The export steps |
| `adlabel/core.py`, `cli.py`, `web.py` | sign, check, fix; command line; local web app |
| `evals/` | Test set and one script per acceptance check |

## Risks

| Risk | Response |
|---|---|
| Label checker is graded on labels it drew itself | Plant defects by construction, tune on separate seeds, compare with an OCR engine that knows nothing of the template |
| Fingerprints match lookalike ads that share a layout | Half of the 2,000 other images copy the brand, layout and button of a registered ad |
| Every signed file carries the same label, so labels match each other | The label area is excluded from the fingerprint |
| Library code opens the network unseen | Remote manifest and OCSP fetch off; watch the process tree, with a positive control |
| Reading as legal advice | Verdicts never say "compliant"; judgement calls are left to a person |

## Order
1. Prior art, rules file. 2. Label drawing and checking. 3. Signing and records. 4. Fingerprint. 5. Stress steps. 6. CLI and web app. 7. Test set and evaluations. 8. verify.py, documents, CI.
