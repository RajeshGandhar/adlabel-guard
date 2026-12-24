# AdLabel Guard: check that an AI ad is honestly labelled, and stays labelled

## Problem
India's 2026 IT Rules require labels and metadata on synthetic content, and the ad industry body ASCI published AI labelling guidelines in September 2026. Labels are lost when a designer exports, crops or forwards a file. Build a check that an agency runs before an ad goes live.

## Prior work to read first
- The IT Rules amendment of February 2026 and the ASCI guidelines, from the official text. Confirm the start date and current wording; press summaries differ.
- C2PA specification and the c2pa-rs / c2pa tools
- "The C2PA Survival Matrix" by Modelia (a vendor, five images per platform)

## Build
1. `adlabel sign`: record how a creative was made (which parts are AI, which tool, who approved), write C2PA metadata, and add a visible label in English and Hindi that fits the layout.
2. `adlabel stress`: run the file through a pipeline that copies what happens in real work: resize for each placement, crop, screenshot, JPEG and WebP at several qualities, video re-encode, metadata strip, messenger-style compression.
3. `adlabel check`: after each step, is the visible label still readable (size, contrast, not cropped), is the metadata valid, and can the file be matched to its record by perceptual fingerprint?
4. A rules file that turns each official requirement into a check, with the source quoted. When the rule is a judgement call, the tool says "a person must decide" and explains why.
5. A small web app: drop in an image or a short video, see the verdict, fix it, download the ready file and a one-page record.
6. A test set of 200 openly licensed or generated creatives in common ad sizes.

## Hard parts
Reading a small label over a busy picture. Fingerprints that survive crops but do not match lookalikes. Not claiming legal certainty.

## Acceptance checks
1. For 200 creatives and every pipeline step, publish the survival rate of the visible label, the metadata and the fingerprint.
2. Fingerprint matching: at least 95% found after a single step, and at most 1% wrong matches against 2,000 other images.
3. Unreadable labels are caught in at least 95% of 200 planted cases, with at most 5% false alarms.
4. A tampered record or edited metadata is always rejected (100 attempts).
5. Every rule in the rules file has an official source link and date.
6. Files are processed on the user's machine; a network canary proves nothing is uploaded.
