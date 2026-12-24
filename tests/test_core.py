import json

import cv2
import numpy as np
import pytest

from adlabel import core, label, legible, media, rules, stress, text
from adlabel.store import Store, Tampered, canonical, sha256
from evals import creatives


def test_hindi_is_shaped_after_english_words():
    """One script per run: a mixed line once came out with loose vowel signs."""
    alone, _ = text.shape("निर्मित")
    mixed, _ = text.shape("AI निर्मित")
    assert [g[0] for g in mixed][-len(alone):] == [g[0] for g in alone]
    assert len(alone) < len("निर्मित")  # letters joined into fewer shapes


@pytest.mark.parametrize("size", sorted({s[:2] for s in creatives.SIZES}))
@pytest.mark.parametrize("kind", ["created", "enhanced"])
def test_label_fits_every_size_and_can_be_read(size, kind):
    image = creatives.make(3, 3003, size)
    spec = label.plan(image, kind)
    x0, y0, x1, y1 = spec["plate"]
    assert 0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1]
    found = legible.check_known(label.draw(image, spec), spec, [[1, 0, 0], [0, 1, 0]])
    assert found["readable"], found


def test_label_is_refused_when_it_cannot_fit():
    with pytest.raises(ValueError, match="does not fit"):
        label.plan(np.zeros((20, 40, 3), np.uint8))


def test_contrast_matches_wcag_reference_values():
    assert legible.contrast((255, 255, 255), (0, 0, 0)) == pytest.approx(21)
    assert legible.contrast((0x76, 0x76, 0x76), (255, 255, 255)) == pytest.approx(4.54, abs=0.01)


def test_unlabelled_creative_has_no_label(creative):
    assert not legible.search(media.decode(creative))["lines"]


@pytest.mark.parametrize("mime", ["image/png", "image/jpeg", "image/webp"])
def test_sign_then_check(creative, details, store, mime):
    out, record = core.sign(media.encode(media.decode(creative), mime), details, store)
    result = core.check(out, store)
    assert media.kind(out) == mime
    assert result["metadata"]["status"] == "valid" and result["label"]["readable"]
    assert result["match"]["id"] == record["id"]
    assert result["verdict"] == "person"  # never "compliant": people still have to decide


def test_approver_stays_out_of_the_public_file(creative, store, details):
    out, _ = core.sign(creative, dict(details, approved_by="Zyxwv Approver"), store)
    assert b"Zyxwv" not in out


def test_export_loses_metadata_and_fix_restores_it(creative, details, store):
    out, record = core.sign(creative, details, store)
    exported = stress.IMAGE_STEPS["jpeg_70"][1](out)
    before = core.check(exported, store)
    assert before["metadata"]["status"] == "missing" and before["match"]["id"] == record["id"]
    assert before["verdict"] == "fix"
    fixed, new = core.fix(exported, store)
    after = core.check(fixed, store)
    assert after["metadata"]["status"] == "valid" and after["label"]["readable"]
    assert new["replaces"] == record["id"]


def test_fix_replaces_a_covered_label(details, store):
    out, record = core.sign(media.encode(creatives.make(8, 8008, (600, 500)), "image/png"), details, store)
    image = media.decode(out)
    x0, y0, x1, y1 = record["label"]["plate"]
    cv2.rectangle(image, (x0, y0), ((x0 + x1) // 2, y1), (40, 90, 200), -1)
    covered = media.encode(image, "image/png")
    assert not core.check(covered, store)["label"]["readable"]
    fixed, _ = core.fix(covered, store)
    assert core.check(fixed, store)["label"]["readable"]


def test_fix_without_a_record_asks_how_it_was_made(creative, details, store):
    with pytest.raises(ValueError, match="how it was made"):
        core.fix(creative, store)
    fixed, _ = core.fix(creative, store, details)
    assert core.check(fixed, store)["metadata"]["status"] == "valid"


def test_missing_details_are_refused(creative, store, details):
    with pytest.raises(ValueError, match="approved by"):
        core.sign(creative, dict(details, approved_by=" "), store)


def test_changed_record_is_refused(creative, details, store):
    _, record = core.sign(creative, details, store)
    path = store.records / (record["id"] + ".json")
    envelope = json.loads(path.read_text(encoding="utf-8"))
    envelope["body"]["approved_by"] = "Someone else"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    with pytest.raises(Tampered):
        store.get(record["id"])


def test_padding_byte_change_is_refused(creative, details, store):
    """C2PA alone accepts some changes inside its own padding, so the receipt has to catch them."""
    webp = media.encode(media.decode(creative), "image/webp")
    out = bytearray(core.sign(webp, details, store)[0])
    out[-2000] ^= 1
    assert core.check_metadata(bytes(out), "image/webp", store)["status"] == "invalid"


def test_file_signed_on_another_machine_is_not_vouched_for(creative, details, store, tmp_path):
    out, _ = core.sign(creative, details, Store(tmp_path / "other"))
    assert core.check(out, store)["metadata"]["status"] == "foreign"


def test_record_ids_cannot_leave_the_folder(store):
    with pytest.raises(Tampered):
        store.get("../keys/chain")


def test_unsupported_files_are_refused():
    for data in (b"", b"not a picture", b"GIF89a" + bytes(40)):
        with pytest.raises(media.Unsupported):
            media.kind(data)


def test_rules_have_official_sources_and_real_quotes():
    data = rules.load()
    gazette = " ".join(rules.GAZETTE_TEXT.read_text(encoding="utf-8").split())
    for rule in data["rule"]:
        source = data["sources"][rule["source"]]
        assert source["url"].startswith(("https://egazette.gov.in/", "https://www.meity.gov.in/",
                                         "https://www.ascionline.in/"))
        assert source["date"] and rule["why"] and rule["check"] in rules.CHECKS
        if rule["source"] == "it_rules_2026":
            assert rule["quote_kind"] == "verbatim" and rule["quote"] in gazette


def test_drafts_never_decide_the_verdict():
    base = {"status": "pass", "source_status": "in force"}
    assert rules.verdict([base, {"status": "fail", "source_status": "draft"}])[0] == "pass"
    assert rules.verdict([base, {"status": "person", "source_status": "in force"}])[0] == "person"


def test_canonical_form_is_stable():
    assert sha256(canonical({"b": 1, "a": "हि"})) == sha256(canonical({"a": "हि", "b": 1}))


def test_short_video(details, store):
    images = []
    for i in range(12):
        images.append(creatives.make(5, 5005, (320, 240)))
        cv2.circle(images[-1], (40 + i * 18, 120), 14, (0, 220, 255), -1)
    out, record = core.sign(media.make_video(images), details, store)
    result = core.check(out, store)
    assert result["type"] == "video" and result["metadata"]["status"] == "valid" and result["label"]["readable"]
    again = core.check(stress.VIDEO_STEPS["reencode_32"][1](out), store)
    assert again["metadata"]["status"] == "missing" and again["match"]["id"] == record["id"]


def test_label_must_stay_for_the_whole_video(details, store):
    images = [creatives.make(5, 5005, (320, 240))] * 12
    out, record = core.sign(media.make_video(images), details, store)
    seen = [0]

    def hide_late(image):
        seen[0] += 1
        return images[0] if seen[0] > 8 else image

    result = core.check(media.transcode(out, hide_late), store)
    assert not result["label"]["readable"]
    assert result["label"]["frames"][0]["readable"] and not result["label"]["frames"][-1]["readable"]


def test_sound_is_kept(details, store):
    """Labelling re-encodes the picture and must not lose the sound track."""
    import io

    import av

    sink = io.BytesIO()
    with av.open(sink, "w", format="mp4") as target:
        video, sound = target.add_stream("libx264", rate=12), target.add_stream("aac", rate=44100)
        context = video.codec_context
        context.width, context.height, context.pix_fmt = 320, 240, "yuv420p"
        for _ in range(12):
            target.mux(video.encode(av.VideoFrame.from_ndarray(creatives.make(5, 5005, (320, 240)), format="bgr24")))
        for i in range(43):
            wave = np.sin(np.arange(i * 1024, (i + 1) * 1024) * 0.06).astype(np.float32)[None]
            frame = av.AudioFrame.from_ndarray(wave, format="fltp", layout="mono")
            frame.sample_rate, frame.pts = 44100, i * 1024
            target.mux(sound.encode(frame))
        target.mux(video.encode(None))
        target.mux(sound.encode(None))
    assert not media.probe(media.make_video([creatives.make(5, 5005, (320, 240))]))["has_audio"]
    out, _ = core.sign(sink.getvalue(), details, store)
    result = core.check(out, store)
    assert result["has_audio"]
    assert next(r for r in result["rules"] if r["id"] == "IT-AUDIO")["status"] == "person"
