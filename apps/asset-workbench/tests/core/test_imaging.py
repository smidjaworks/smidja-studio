from asset_workbench.web.imaging import image_response


def test_a_served_picture_is_never_sniffed_or_run(tmp_path):
    picture = tmp_path / "render.svg"
    picture.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")

    answer = image_response(str(picture), "r1")

    assert answer.media_type == "image/svg+xml"
    assert answer.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in answer.headers["content-security-policy"]
    assert "script-src" not in answer.headers["content-security-policy"]


def test_a_served_file_that_is_no_picture_is_a_download(tmp_path):
    page = tmp_path / "out.html"
    page.write_text("<script>alert(1)</script>", encoding="utf-8")

    answer = image_response(str(page), "r1")

    assert answer.media_type == "application/octet-stream"
    assert answer.headers["content-disposition"] == "attachment"
