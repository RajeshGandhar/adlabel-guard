# AdLabel Guard

India now expects AI-made ads to carry a visible label and embedded metadata, but both get lost when a designer crops, exports or forwards the file. AdLabel Guard labels and signs a creative, then checks before it goes live that the label can still be read and the file can still be traced to its record.

<!-- headline -->
<!-- /headline -->

![Share of files whose label, metadata and record survive each export step](results/survival.png)

It does not say whether an ad is legal. Where a rule is a judgement call, it says a person must decide, and why.

## Quick start

Needs Python 3.12 or newer. From this folder:

```
python -m venv .venv
.venv\Scripts\activate          (Linux and macOS: source .venv/bin/activate)
pip install -e .

adlabel sign demo/ad.png --title "Festival banner" --ai-part background --tool "Demo generator" --approved-by "Your name"
adlabel check demo/ad.labelled.png
adlabel stress demo/ad.labelled.png
adlabel web
```

`adlabel web` opens a page on your own computer: drop in an image or a short MP4, read the verdict, fix it, then download the ready file and a one-page record. `adlabel fix FILE` does the same repair from the command line.

## What it checks

| Layer | Question | How |
|---|---|---|
| Label | Can the English and Hindi wording be read? | Lines up the known letters with the pixels, then measures height, contrast, cropping and obstruction |
| Metadata | Is this exactly the file that was issued? | C2PA manifest, signed local record, signed hash of the whole file |
| Record | With the metadata gone, whose file is this? | Local image features, a geometric fit, then a block-by-block comparison |

Each requirement in [the rules file](adlabel/data/rules-india.toml) has its official link, date, clause, who it binds, and either a check or a reason why a person must decide.

## Results

<!-- checks -->
<!-- /checks -->

<!-- intervals -->
<!-- /intervals -->

<details><summary>Every step</summary>

<!-- survival -->
<!-- /survival -->

Short videos, 20 clips:

<!-- survival_video -->
<!-- /survival_video -->
</details>

Every number comes from a script in `evals/` and a file in `results/`. Run them all with:

```
python verify.py
```

## Limits

- **The test ads are drawn by code, not real campaigns.** Photographs, faces and dense retail layouts may behave differently.
- **The export steps are imitations.** No file was uploaded to a real platform. The [Modelia study](https://modelia.ai/blog/c2pa-survival-matrix-instagram-linkedin-x-whatsapp) did that, with five images.
- **The label checker knows only its own wordings and typeface.** It will not recognise another tool's label or a platform's own badge.
- **The size rule is a reading, not a law.** The IT Rules give no number. The tool applies ASCI's video disclaimer size to every format. <!-- area -->
<!-- /area -->
- **Records live on one machine.** Other C2PA tools will show the signer as unknown, and the signing time comes from the computer's clock.
- **Wrong matches were measured against 200 records.** A much larger library needs a new measurement.
- Audio is not checked. In videos, five sampled frames are checked, not every frame.
- The ASCI guidelines start three months after publication. They are signed 17 September 2026 and do not state the publication date.

## Related work

[C2PA](https://spec.c2pa.org/) and [c2pa-python](https://github.com/contentauth/c2pa-python) provide the signed metadata used here. The [soft-binding benchmark](https://arxiv.org/abs/2610.04151) compares fingerprints and watermarks at far larger scale. [telltale](https://github.com/afkzonagroup/telltale) and [agent-disclosure](https://github.com/agentwares/agent-disclosure) address the EU AI Act. None of the tools found measures whether a visible label can still be read. Details are in [PRIOR-ART.md](PRIOR-ART.md).

## How it was built

Built with Claude Code from [SPEC.md](SPEC.md), without a person reviewing the code along the way. It was checked by unit tests, by the acceptance checks in `verify.py`, and by using the web app in a browser. Thresholds were set on separate development data before the published numbers were measured. [DECISIONS.md](DECISIONS.md) gives the reasons and [REPORT.md](REPORT.md) lists what was left out.

Code is MIT. The bundled Mukta font is under the SIL Open Font License.
