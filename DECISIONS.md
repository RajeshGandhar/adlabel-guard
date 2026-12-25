# Decisions

Each entry: what was chosen, and why it would hold up in a design review.

1. **The verdict never says "compliant".** It is "fix", or "machine checks pass, a person must decide". Whether an ad needs a label turns on materiality, truth and consent, which are not in the pixels.

2. **The rules file says who each rule binds.** The IT Rules put the labelling duty on intermediaries. ASCI binds the advertiser. An agency still wants the IT Rules checks, because the platform will apply them at upload.

3. **Gazette text is quoted, ASCI text is mostly paraphrased.** The Gazette is a public legal instrument. The ASCI documents are copyrighted, so one short line is quoted and the rest is restated with a clause number and link. `quote_kind` records which is which, and a test checks every Gazette quote against the stored text.

4. **Minimum letter height: 26/1080 of the short side, and never under 9 px.** The IT Rules and the 2026 ASCI guidelines give no size. ASCI's disclaimer guidelines give 26 px on a 1080-line video frame and apply "where applicable". Using that share for stills is this project's reading. The 9 px floor is a project choice, because the share alone would allow 2 px letters on a 728 x 90 banner.

5. **Minimum contrast: 4.5 to 1, from WCAG 2.2.** ASCI asks for contrast and gives no number.

6. **Label on a solid plate.** ASCI's disclaimer text suggests an opaque block, and it makes contrast independent of the picture.

7. **HarfBuzz and our own outline filling, not Pillow text.** Pillow on Windows had no complex-script shaping here and would draw Hindi wrongly. Shaping per script run was needed too: a mixed "AI निर्मित" line came out broken when the script was guessed from the first letters.

8. **Legibility is measured, not guessed by a model.** The wording is known, so the checker can line up the expected letters and measure height, contrast, visibility and match in each part of the line. Each failure has a reason. The cost is that it only knows its own wordings and typeface.

9. **With a record, both languages must be readable. Without one, a single readable line is enough.** The agency chose two languages, so losing one is a defect. No rule read here demands Hindi, so a stranger's file is not failed for lacking it.

10. **Local features plus a block comparison, not a perceptual hash.** The October 2026 soft-binding benchmark reports PDQ at 0% recall on a 70% crop. Learned embeddings do better, but need a large model file and match on meaning, which is the wrong bias for lookalike ads.

11. **The label area is left out of the fingerprint.** Every signed file carries the same words, so otherwise all of them would match each other a little.

12. **Votes for a record count by how distinctive they are.** A letter from a common headline fits many records equally well, a detail of the product fits one. Counting them the same let headlines outvote products once the store held 200 records.

13. **A match must contain the original or be contained in it.** Two ads that share a headline line up at the headline and hang over the edges. This removed the strongest wrong matches seen in development.

14. **A signed receipt with the hash of the issued file.** C2PA leaves reserved padding outside its signature, so some changed bytes still validate. That is by design and does not alter any claim, but "edited metadata is always rejected" needs every byte covered.

15. **Each machine has its own certificate authority, and the root key is thrown away.** No paid certificate is needed. The cost: other C2PA tools will show the signer as unknown.

16. **The approver's name stays in the local record.** The public file carries only a record id and hash.

17. **Remote manifests, OCSP and time-stamping are off.** The C2PA library would otherwise fetch a web address chosen by whoever made the file. The cost: signing time comes from the computer's own clock.

18. **PyAV instead of the ffmpeg program.** Starting `ffmpeg.exe` took over two seconds each time on the build machine. PyAV runs the same codecs in-process and leaves no temporary files. Its wheels bundle x264, which is GPL. This repository does not redistribute them.

19. **Generated test creatives.** The working rules ask for synthetic data only, and nothing drawn from a seed needs a licence. The cost is stated in the README: these are not real photographs.

20. **Development and test seeds are separate.** Thresholds were set on brands 70000 and up and planted-label seeds 0 to 199. The published numbers use creatives 0 to 199, others from scene 500000, and planted-label seeds from 100000. A fault in candidate voting showed up on the published creatives. It was fixed on development seeds, so the published fingerprint figures are a second measurement.

21. **Planted defects hit both languages.** In the first draft a sticker could cover the English and leave the Hindi clear. That label can still be read, so calling it unreadable was a fault in the test, found on development seeds.

22. **2,000 other images, half of them lookalikes.** Random images would make the 1% limit easy. A lookalike copies the brand, layout, logo and button of a registered ad, and carries the same AI label.

23. **Standard library web server, bound to 127.0.0.1.** One page and four endpoints do not need a framework. The page has a strict content policy, requests need a token, and unknown host names are refused.

24. **Git identity.** The machine had none, so commits use a neutral local identity instead of putting a personal email address into the history.

25. **The shortlist stays at 6 after the Linux run.** A reviewing session repeated the full run on Linux. One file was not found there, because its own record came seventh in the votes and only the first six are checked. A longer shortlist would find it. But that size was set on development data before the published numbers were measured (decision 20), and changing it after seeing a test result would turn the test into tuning data. So the difference is reported and the setting stays. The cost: on Linux the weakest step is at 95.5%, close to the 95% limit.

26. **INTERVIEW.md is not kept in this repository.** CLAUDE.md asks for it. It holds the owner's own notes for explaining the project, and nothing the project needs, so it stays with the owner.
