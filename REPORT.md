# Report

## What was built

- `adlabel sign`, `check`, `fix`, `stress` and `web`, for PNG, JPEG, WebP and MP4.
- A rules file with 15 rules from four official documents, each with a link, date and clause.
- A generated test set: 200 creatives in 13 ad sizes, 20 short clips, 2,000 other images of which half are lookalikes, and 400 labels planted as readable or unreadable.
- `verify.py`, which measures every acceptance check again from a clean state.

## What was measured

<!-- headline -->
**After an export step, 99.06% of files could still be matched to their signed record.** Valid metadata was left in 0% and a readable label in 87.69%. (3,200 exported files: 200 creatives, 16 steps.)
<!-- /headline -->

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

### Images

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

### Short videos (20 clips)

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

### Why labels failed

<!-- label_lost -->
| Step | Why the label failed (files) |
|---|---|
| Resized to half | too small: 91 |
| Fitted to another placement, with bars | too small: 86; not found: 1; covered, blurred or on a busy background, too small: 1 |
| Cropped to fill another placement | too small: 18; outside the frame: 5; cut off, too small: 2; covered, blurred or on a busy background, too small: 1; not found: 1 |
| Centre crop, 80% of each side | cut off: 20 |
| Top-left crop, 70% of each side | cut off: 91; outside the frame: 36; cut off, outside the frame: 31; covered, blurred or on a busy background, cut off, low contrast: 3 |
| Messenger, data saver (800 px, JPEG 45) | too small: 7 |
<!-- /label_lost -->

A lost label here is mostly the checker working as intended: when a large square is squeezed into a 300 x 250 slot, its label is too small. The remedy is `adlabel fix`, which draws a new one for the new size.

<!-- area -->
The label covers 6.48% of the creative in the median case and 52.56% in the worst one, a small banner.
<!-- /area -->

### Tampering

<!-- c2pa_alone -->
C2PA validation on its own still answered "trusted" for 9 of 10 random byte changes inside the manifest area.
<!-- /c2pa_alone -->
Those bytes are padding that C2PA leaves out of its signature by design, so no claim was altered and this is not a flaw in C2PA. The signed receipt refused all of them.

## What went wrong on the way

- **The first run on the published creatives found only 72.5% of untouched files by fingerprint** ([log](results/history/first-run-before-voting-fix.txt)). Development had matched each file against a one-record index, so the step that picks candidates was never tested. Its strongest features were letters of the AI label, which records leave out. Voting now uses features of every strength, and a feature counts for more when it fits one record clearly better than others. This was checked on development creatives against 200 records, and the published set was measured again. The acceptance targets and the match thresholds did not change. The published figures therefore come from a second look at the same held-out creatives.
- **The first planted-label set was partly wrong.** Some "unreadable" labels still had one clear language. This was found and fixed on development seeds.
- **Hindi next to English was drawn with loose vowel signs** until each script was shaped on its own.
- **Refused uploads closed the connection** before the browser could show the reason.

## Known weak spots

- **Two ads with the same headline in the same layout can be confused.** It happens when the product is small or hidden, so the text is most of what there is to compare. Thin banners are the usual case, but square ads were affected too. Each wrong match is listed in [results/lookalikes.json](results/lookalikes.json). Treat a fingerprint match as a lead, not as proof.
- **A crop that keeps less than 30% of the original is not matched.** This is deliberate. Turning a tall 300 x 600 banner into a wide video frame keeps less than that.

## Left out, or not verified

- **No real platform uploads.** The export steps are imitations. Each writes a new file without copying metadata, so the 0% for metadata is a result of that choice, not a finding about any platform.
- **No real photographs.** The working rules ask for synthetic data.
- **No independent reader.** Legibility was not compared with people or with an OCR engine. The planted defects are the only ground truth.
- **No model evaluation.** SPEC.md asks for none, and no paid service was used.
- **CI had not run while this was being built**, because nothing was pushed. A reviewing session ran the command of the offline Linux job by hand on Linux, and the tests passed with only a loopback device. CI first ran on GitHub on 25 December 2026: the fast job passed on Linux and on Windows, and the offline job passed. How its runs end now is on the repository's Actions page.
- **One other machine.** <!-- second_machine -->
A reviewing session repeated the full run on Linux with Python 3.13. Every acceptance threshold was met, and 5 of 6 result files were identical to the ones published here. The survival run differed: the weakest step found 191 of 200 records (95.5%), and 99.03% after any export step. One file made the difference: its own record was number 7 on the shortlist, and only the first 6 are checked. Checked directly, it matches. Arithmetic differs a little from one system to the next, and that decides such a close call. The numbers on this page are from Windows.
<!-- /second_machine -->
- **The October 2026 MeitY advisory** has no official copy that could be found, so it is mentioned in PRIOR-ART.md and is not a rule here.
- **The April 2026 draft** was read as a search extract of the official notice, not as the full document. It is marked as a draft and never affects the verdict.
- **Only one label position is offered.** It avoids busy areas but may still cover part of the product.
- **Legal review.** The rules file is an engineering reading and no lawyer has checked it.
