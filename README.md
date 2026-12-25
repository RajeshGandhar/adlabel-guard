# AdLabel Guard

India now expects AI-made ads to carry a visible label and embedded metadata, but both get lost when a designer crops, exports or forwards the file. AdLabel Guard labels and signs a creative, then checks before it goes live that the label can still be read and the file can still be traced to its record.

<!-- headline -->
**After an export step, 99.06% of files could still be matched to their signed record.** Valid metadata was left in 0% and a readable label in 87.69%. (3,200 exported files: 200 creatives, 16 steps.)
<!-- /headline -->

![Share of files whose label, metadata and record survive each export step](results/survival.png)

It does not say whether an ad is legal. Where a rule is a judgement call, it says a person must decide, and why.

## In plain words

**What it does.** AdLabel Guard puts an "AI-generated" label on an ad in English and Hindi, signs the file, and keeps a record of how the ad was made. Before the ad goes live, it checks that people can still read the label and that the file can still be matched to its record.

**Who it is for**

- Agencies and in-house teams that make ads with AI tools.
- Designers who crop, resize and export the same creative for many placements.
- Brands that must be able to say later which ad was made with AI, with which tool, and who approved it.

**Why it is useful.** A label that looks fine in the design file can be cut off or too small in the version that is published. Finding that before launch is a quick fix. Finding it afterwards is not.

**How it works**

1. **Sign:** the tool draws the label, writes signed metadata into the file and saves a signed record with a fingerprint of the picture.
2. **Export:** you crop, resize or send the file as usual.
3. **Check:** the tool reads the label from the pixels, checks the metadata, and looks for the matching record if the metadata is gone.
4. **Fix:** if something is missing, it labels and signs the file again from that record.

**How to use it.** Run `adlabel web` for a page where you drop in a file, or use the commands below. Everything stays on your own computer.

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
| Check | Target | Measured |
|---|---|---|
| Record found after one step | at least 95% | lowest step 96% (cropped to fill another placement) |
| Wrong matches, 2,000 other images | at most 1% | 0.25% (5); lookalikes only 0.2% |
| Unreadable labels caught | at least 95% | 100% of 200 |
| False alarms on readable labels | at most 5% | 0.5% of 200 |
| Tampering refused | all | 100 of 100 |
| Files sent off the computer | none | 0 connections |
<!-- /checks -->

<!-- intervals -->
95% intervals: record found after the weakest step 92.31 to 97.96%, unreadable labels caught 98.12 to 100%, false alarms 0.09 to 2.78%, wrong matches 0.11 to 0.58%, tampering refused 96.3 to 100%.
<!-- /intervals -->

<!-- second_machine -->
A reviewing session repeated the full run on Linux with Python 3.13. Every acceptance threshold was met, and 5 of 6 result files were identical to the ones published here. The survival run differed: the weakest step found 191 of 200 records (95.5%), and 99.03% after any export step. One file made the difference: its own record was number 7 on the shortlist, and only the first 6 are checked. Checked directly, it matches. Arithmetic differs a little from one system to the next, and that decides such a close call. The numbers on this page are from Windows.
<!-- /second_machine -->

<details><summary>Every step</summary>

<!-- survival -->
| Step | Label readable | Metadata valid | Record found |
|---|---:|---:|---:|
| Sent as a file, unchanged | 100% | 100% | 100% |
| Metadata stripped, picture unchanged | 100% | 0% | 100% |
| Resized to half | 54.5% | 0% | 97% |
| Fitted to another placement, with bars | 56% | 0% | 98.5% |
| Cropped to fill another placement | 86.5% | 0% | 96% |
| 5% cut from every edge | 100% | 0% | 99.5% |
| Centre crop, 80% of each side | 90% | 0% | 99% |
| Top-left crop, 70% of each side | 19.5% | 0% | 97% |
| Phone screenshot | 100% | 0% | 99% |
| JPEG quality 90 | 100% | 0% | 100% |
| JPEG quality 70 | 100% | 0% | 100% |
| JPEG quality 40 | 100% | 0% | 99.5% |
| WebP quality 80 | 100% | 0% | 99.5% |
| WebP quality 50 | 100% | 0% | 100% |
| Messenger, standard (1600 px, JPEG 70) | 100% | 0% | 100% |
| Messenger, data saver (800 px, JPEG 45) | 96.5% | 0% | 100% |
| Placed in a video, H.264 CRF 28 | 100% | 0% | 100% |
<!-- /survival -->

Short videos, 20 clips:

<!-- survival_video -->
| Step | Label readable | Metadata valid | Record found |
|---|---:|---:|---:|
| Sent as a file, unchanged | 100% | 100% | 100% |
| Metadata stripped, picture copied | 100% | 0% | 100% |
| H.264 re-encode, CRF 23 | 100% | 0% | 100% |
| H.264 re-encode, CRF 32 | 100% | 0% | 100% |
| Resized to half | 0% | 0% | 100% |
| Centre crop, 80% of each side | 95% | 0% | 100% |
| Messenger (long side 848 px, CRF 30) | 100% | 0% | 100% |
<!-- /survival_video -->
</details>

Every number comes from a script in `evals/` and a file in `results/`. Run them all with:

```
python verify.py
```

This can take half an hour on a busy laptop. `python verify.py --fast` skips the image measurements.

## Limits

- **The test ads are drawn by code, not real campaigns.** Photographs, faces and dense retail layouts may behave differently.
- **The export steps are imitations.** Each one writes a new file without copying metadata, as many tools do, so the 0% for metadata follows from that choice. No file was uploaded to a real platform. The [Modelia study](https://modelia.ai/blog/c2pa-survival-matrix-instagram-linkedin-x-whatsapp) did that, with five images.
- **The label checker knows only its own wordings and typeface.** It will not recognise another tool's label or a platform's own badge.
- **The size rule is a reading, not a law.** The IT Rules give no number. The tool applies ASCI's video disclaimer size to every format. <!-- area -->
The label covers 6.48% of the creative in the median case and 52.56% in the worst one, a small banner.
<!-- /area -->
- **Records live on one machine.** Other C2PA tools will show the signer as unknown, and the signing time comes from the computer's clock.
- **A fingerprint match is a lead, not proof.** Two ads with the same headline and layout can be confused. Wrong matches were measured against 200 records, and a much larger library needs a new measurement.
- Audio is not checked. In videos, five sampled frames are checked, not every frame.
- The ASCI guidelines start three months after publication. They are signed 17 September 2026 and do not state the publication date.

## Related work

[C2PA](https://spec.c2pa.org/) and [c2pa-python](https://github.com/contentauth/c2pa-python) provide the signed metadata used here. The [soft-binding benchmark](https://arxiv.org/abs/2610.04151) compares fingerprints and watermarks at far larger scale. [telltale](https://github.com/afkzonagroup/telltale) and [agent-disclosure](https://github.com/agentwares/agent-disclosure) address the EU AI Act. None of the tools found measures whether a visible label can still be read. Details are in [PRIOR-ART.md](PRIOR-ART.md).

## How it was built

Built with Claude Code from [SPEC.md](SPEC.md), without a person reviewing the code along the way. It was checked by unit tests, by the acceptance checks in `verify.py`, and by using the web app in a browser. Thresholds were set on separate development data before the published numbers were measured. [DECISIONS.md](DECISIONS.md) gives the reasons and [REPORT.md](REPORT.md) lists what was left out. A second Claude Code session reviewed it on 2026-12-25 and repeated the full run on Linux. The one difference it found is described under the main result.

Code is MIT. The bundled Mukta font is under the SIL Open Font License.
