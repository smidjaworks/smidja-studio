from asset_workbench.review_stage import ReviewStage


def test_keep_and_discard_track_the_set():
    review = ReviewStage()
    review.keep("a")
    review.keep("b")
    assert review.count == 2
    review.keep("a", False)
    assert review.count == 1


def test_kept_images_preserve_order():
    review = ReviewStage()
    images = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    review.keep_all(["c", "a"])
    kept = review.kept_images(images)
    assert [i["id"] for i in kept] == ["a", "c"]


def test_clear_empties_the_set():
    review = ReviewStage()
    review.keep_all(["a", "b"])
    review.clear()
    assert review.count == 0


def test_keep_all_with_keep_false_discards_just_those_ids():
    review = ReviewStage()
    review.keep_all(["a", "b", "c"])
    review.keep_all(["a", "c", "unknown"], keep=False)
    assert review.kept == {"b"}
