# Prior art

Searched 24 December 2026. "Read" means the text itself was opened; "secondary" means only reports or a search summary were seen.

## The rules

| Source | Status | What matters here |
|---|---|---|
| [G.S.R. 120(E), IT Rules Amendment 2026](https://egazette.gov.in/WriteReadData/2026/269993.pdf), dated 10 Feb 2026, in force 20 Feb 2026 | Read (Gazette PDF) | Rule 3(3) requires a prominent label plus "permanent metadata" with a unique identifier. The duty is on **intermediaries**, not on an agency. There is **no numeric size**. |
| [MeitY notice, draft second amendment](https://www.meity.gov.in/static/uploads/2026/04/ec197f1206279efb4964965f0dede6c1.pdf), 21 Apr 2026 | Secondary (search extract of the notice) | Proposes a label shown continuously for the whole duration. No evidence found that it was finalised. |
| [ASCI guidelines on synthetically generated content](https://www.ascionline.in/wp-content/uploads/2026/09/Guidelines-for-Responsible-Labelling-of-Synthetically-Generated-Content-in-Advertising.pdf), signed 17 Sep 2026 | Read (PDF) | Binds advertisers. A label is needed only where the content materially influences the consumer. Gives wording examples, no size. Effective three months after publication. |
| [ASCI disclaimer guidelines](https://www.ascionline.in/the-asci-code-guidelines/), 13 Jul 2023 | Read (web page, through a fetch tool) | Lowercase text at least 26 px on a 1080-line frame, contrasting colour, at least 4 seconds per line. |

Where press summaries differ from the text:
- Reports give 29 September 2026 as the ASCI issue date and 29 December as the start. The document is signed 17 September and says three months "from the date of their publication", without stating that date. The start is therefore 17 to 29 December 2026 depending on the reading.
- Some articles still repeat a 10% surface-area label. That was in the October 2025 draft and is not in the notified text.
- An October 2026 MeitY advisory to platforms was [reported by MediaNama](https://www.medianama.com/2026/10/223-meity-labelling-social-media-synthetic-content/). No official copy was found, so it is not in the rules file.

## Tools and studies

| Work | Does well | Leaves open |
|---|---|---|
| [C2PA specification](https://spec.c2pa.org/) and [c2pa-rs](https://github.com/contentauth/c2pa-rs) / [c2pa-python](https://github.com/contentauth/c2pa-python) | Signed provenance, tamper evidence. This project uses it. | Says nothing about the visible label. The manifest is lost when a file is re-encoded. |
| [The C2PA Survival Matrix](https://modelia.ai/blog/c2pa-survival-matrix-instagram-linkedin-x-whatsapp) (Modelia, 3 Nov 2026) | Real uploads to four real platforms. Manifest gone on all four; its watermark decoded on 5 of 5 images. | A vendor testing its own product, five images. Calls a visible label strip-proof by definition and does not measure legibility, crops or fingerprints. |
| [Watermarks and Fingerprints as Soft Bindings](https://arxiv.org/abs/2610.04151) (Oct 2026) | The strongest fingerprint study found: 21 descriptors, 35 image transforms, about 100,000 distractors. At a 70% centre crop PDQ recall@1 was 0% and DINOv2-S 91% (from an extracted summary). | No ads, no visible labels, no label survival. |
| [telltale](https://github.com/afkzonagroup/telltale), [agent-disclosure](https://github.com/agentwares/agent-disclosure), [ai-label](https://github.com/romebkkk/ai-label), [ai-disclosure-check](https://github.com/sumankrsh/ai-disclosure-check) | Detect or write C2PA, IPTC and XMP marks, aimed at EU AI Act Article 50 | From their descriptions, none measures whether a visible label can be read. ai-disclosure-check says visible labels are not checked. |

## Has someone done the main idea?

Signing, metadata detection and fingerprint recovery all exist, and better-resourced teams maintain them. No tool found measures whether the **visible label** is still readable after ordinary export steps, and none ties that to the Indian rule text. This project sits in that gap:

1. A label check that measures size, contrast, cropping and obstruction from pixels.
2. One survival table with visible label, metadata and fingerprint side by side on the same 200 ad-shaped files.
3. An Indian rules file with quotes and dates that says when a person must decide.
4. A repair path: recover the record by fingerprint, then label and sign again.

"No tool found" describes this search, not a proof that none exists.
