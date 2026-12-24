# Report

## What was built

- `adlabel sign`, `check`, `fix`, `stress` and `web`, for PNG, JPEG, WebP and MP4.
- A rules file with 15 rules from four official documents, each with a link, date and clause.
- A generated test set: 200 creatives in 13 ad sizes, 20 short clips, 2,000 other images of which half are lookalikes, and 400 labels planted as readable or unreadable.
- `verify.py`, which measures every acceptance check again from a clean state.

## What was measured

<!-- headline -->
<!-- /headline -->

<!-- checks -->
<!-- /checks -->

<!-- intervals -->
<!-- /intervals -->

### Images

<!-- survival -->
<!-- /survival -->

### Short videos (20 clips)

<!-- survival_video -->
<!-- /survival_video -->

### Why labels failed

<!-- label_lost -->
<!-- /label_lost -->

A lost label here is mostly the checker working as intended: when a large square is squeezed into a 300 x 250 slot, its label is too small. The remedy is `adlabel fix`, which draws a new one for the new size.

<!-- area -->
<!-- /area -->

### Tampering

<!-- c2pa_alone -->
<!-- /c2pa_alone -->
Those bytes are padding that C2PA leaves out of its signature by design, so no claim was altered and this is not a flaw in C2PA. The signed receipt refused all of them.

## What went wrong on the way

- **The first run on the published creatives found only 72.5% of untouched files by fingerprint** ([log](results/history/first-run-before-voting-fix.txt)). Development had matched each file against a one-record index, so the step that picks candidates was never tested. Its strongest features were letters of the AI label, which records leave out. Voting now uses features of every strength, and a feature counts for more when it fits one record clearly better than others. This was checked on development creatives against 200 records, and the published set was measured again. The acceptance targets and the match thresholds did not change. The published figures therefore come from a second look at the same held-out creatives.
- **The first planted-label set was partly wrong.** Some "unreadable" labels still had one clear language. This was found and fixed on development seeds.
- **Hindi next to English was drawn with loose vowel signs** until each script was shaped on its own.
- **Refused uploads closed the connection** before the browser could show the reason.

## Known weak spots

- **Thin banners with the same headline can be confused.** On a 728 x 90 banner, the headline is most of what there is to compare. The wrong matches seen in development were all of this kind, so treat a fingerprint match on a small banner as a lead, not as proof.
- **A crop that keeps less than 30% of the original is not matched.** This is deliberate. Turning a tall 300 x 600 banner into a wide video frame keeps less than that.

## Left out, or not verified

- **No real platform uploads.** The messenger and screenshot steps are imitations.
- **No real photographs.** The working rules ask for synthetic data.
- **No independent reader.** Legibility was not compared with people or with an OCR engine. The planted defects are the only ground truth.
- **No model evaluation.** SPEC.md asks for none, and no paid service was used.
- **CI has not run**, because nothing was pushed. The offline Linux job in it is untested.
- **The October 2026 MeitY advisory** has no official copy that could be found, so it is mentioned in PRIOR-ART.md and is not a rule here.
- **The April 2026 draft** was read as a search extract of the official notice, not as the full document. It is marked as a draft and never affects the verdict.
- **Only one label position is offered.** It avoids busy areas but may still cover part of the product.
- **Legal review.** The rules file is an engineering reading and no lawyer has checked it.
