"""Pure-function tests for the Tweezerfest backfill.

The DB-touching functions (apply_tags, seed_nicknames, apply_body_augmentation,
backfill) are exercised end-to-end by the CLI against a real Postgres in
local/dev. What we test here is the part with a sharp edge: the body
augmentation regex contract. If the strip pattern ever stops being idempotent,
re-running the backfill would duplicate phrases or corrupt bodies — and that
class of bug is impossible to spot in a diff.
"""

from phishjams.generation.tweezerfest import (
    TIER_DEFINITIVE,
    TIER_STRUCTURAL,
    TIER_WIDELY_CITED,
    TWEEZERFEST_TAG,
    TweezerfestShow,
    _tier,
    augment_body,
)


def _show(**kwargs) -> TweezerfestShow:
    defaults = {
        "show_date": "1994-05-07",
        "venue_name": "The Bomb Factory",
        "city": "Dallas",
        "multi_tweezer_count": 0,
        "jamchart_marked": False,
        "review_mentions": 0,
    }
    defaults.update(kwargs)
    return TweezerfestShow(**defaults)


# ---------------------------------------------------------------------------
# _tier — confidence classification
# ---------------------------------------------------------------------------


class TestTier:
    def test_jamchart_marked_is_definitive(self):
        assert _tier(_show(jamchart_marked=True)) == TIER_DEFINITIVE

    def test_three_review_mentions_is_definitive(self):
        assert _tier(_show(review_mentions=3)) == TIER_DEFINITIVE

    def test_jamchart_beats_low_review_count(self):
        # jamchart authority overrides low community signal
        assert _tier(_show(jamchart_marked=True, review_mentions=0)) == TIER_DEFINITIVE

    def test_two_review_mentions_is_widely_cited(self):
        assert _tier(_show(review_mentions=2)) == TIER_WIDELY_CITED

    def test_one_mention_is_structural_when_no_other_signal(self):
        assert _tier(_show(review_mentions=1)) == TIER_STRUCTURAL

    def test_multi_tweezer_alone_is_structural(self):
        # Phish has played 2 Tweezers in a show 38 times; song count alone is
        # not enough to claim community endorsement.
        assert _tier(_show(multi_tweezer_count=5, review_mentions=0)) == TIER_STRUCTURAL

    def test_zero_signals_is_structural(self):
        # Defensive — shouldn't happen in practice (detection requires ≥1
        # signal), but the classifier should still answer something.
        assert _tier(_show()) == TIER_STRUCTURAL


# ---------------------------------------------------------------------------
# augment_body — the regex contract
# ---------------------------------------------------------------------------


PHRASE_DEF = "Tweezerfest classification: Widely regarded as a definitive Tweezerfest."
PHRASE_WIDE = "Tweezerfest classification: Considered a Tweezerfest by multiple reviewers."
CAT = TWEEZERFEST_TAG


class TestAugmentBody:
    def test_appends_when_no_prior_augmentation(self):
        body = "Show summary line one.\nLine two."
        result = augment_body(body, PHRASE_DEF, CAT)
        assert result.endswith(PHRASE_DEF)
        assert "Show summary line one." in result
        assert result.count(PHRASE_DEF) == 1

    def test_idempotent_on_re_application(self):
        # The whole point: running the backfill twice in a row must not
        # duplicate the phrase.
        body = "Show summary."
        once = augment_body(body, PHRASE_DEF, CAT)
        twice = augment_body(once, PHRASE_DEF, CAT)
        assert once == twice
        assert twice.count("Tweezerfest classification:") == 1

    def test_replaces_when_tier_upgrades(self):
        # Initially "widely cited", then a 4th review comes in and it's now
        # "definitive". Old phrase must be gone, new phrase present.
        body = "Show summary."
        widely = augment_body(body, PHRASE_WIDE, CAT)
        upgraded = augment_body(widely, PHRASE_DEF, CAT)
        assert PHRASE_WIDE not in upgraded
        assert PHRASE_DEF in upgraded
        assert upgraded.count("Tweezerfest classification:") == 1

    def test_strips_when_tier_downgrades_to_structural(self):
        # Empty phrase = structural tier = should remove any prior augment.
        body = "Show summary."
        with_phrase = augment_body(body, PHRASE_DEF, CAT)
        downgraded = augment_body(with_phrase, "", CAT)
        assert "Tweezerfest classification:" not in downgraded
        assert "Show summary." in downgraded

    def test_empty_phrase_on_clean_body_is_noop(self):
        body = "Show summary line one.\nLine two."
        assert augment_body(body, "", CAT).rstrip() == body.rstrip()

    def test_empty_body_with_phrase(self):
        assert augment_body("", PHRASE_DEF, CAT) == PHRASE_DEF

    def test_does_not_eat_inline_marker_phrases(self):
        # If the body legitimately contains the marker phrase mid-line
        # (unlikely but possible), we must not vacuum up content around it.
        # The regex is anchored to line-start.
        body = "Reviewer noted a Tweezerfest classification: was unclear here.\nSet 1 was tight."
        result = augment_body(body, PHRASE_DEF, CAT)
        assert "Reviewer noted a Tweezerfest classification: was unclear here." in result
        assert "Set 1 was tight." in result
        assert result.endswith(PHRASE_DEF)
        # The mid-line marker phrase doesn't add to the count beyond itself
        # plus the appended augmentation.
        assert result.count("Tweezerfest classification:") == 2

    def test_strips_only_targeted_category(self):
        # If we ever add a "Halloween classification:" line to the same body,
        # augmenting the Tweezerfest category must not touch it.
        body = "Show summary.\n\nHalloween classification: 1998 Dark Side of the Moon."
        result = augment_body(body, PHRASE_DEF, CAT)
        assert "Halloween classification: 1998 Dark Side of the Moon." in result
        assert PHRASE_DEF in result
