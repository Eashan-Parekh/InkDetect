import io

import pytest
from conftest import ESSAY, pdf_bytes, picture, upload
from PIL import Image

from inkdetect import ingest


@pytest.mark.parametrize("fmt,name", [("JPEG", "a.jpg"), ("PNG", "a.png"), ("TIFF", "a.tif"), ("WEBP", "a.webp"), ("HEIF", "a.heic")])
def test_accepts_every_listed_image_type(fmt, name):
    if fmt == "HEIF":
        ingest._heif()
    assert ingest.check(picture(fmt=fmt), name).kind == "image"


def test_type_comes_from_content_not_the_name():
    assert ingest.check(picture(), "essay.pdf").kind == "image"
    with pytest.raises(ingest.UploadError, match="not a supported file"):
        ingest.check(b"MZ\x90\x00 this is a program", "essay.jpg")


@pytest.mark.parametrize(
    "content,message",
    [
        (b"", "is empty"),
        (b"%PDF-1.7\nbroken", "damaged"),
        (picture()[:400], "damaged"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "not a supported file"),
        (pdf_bytes(password="secret"), "password protected"),
        (picture(size=(120, 90)), "too small"),
    ],
)
def test_explains_what_is_wrong(content, message):
    with pytest.raises(ingest.UploadError, match=message):
        ingest.check(content, "essay.jpg")


def test_refuses_image_with_too_many_pixels():
    out = io.BytesIO()
    Image.new("1", (12000, 9000)).save(out, "PNG")
    with pytest.raises(ingest.UploadError, match="too large|too many pixels"):
        ingest.check(out.getvalue(), "bomb.png")


def test_refuses_oversized_file_and_too_many_pages(monkeypatch):
    with pytest.raises(ingest.UploadError, match="larger than 60 MB"):
        ingest.check(b"\x00" * (60 * 1024 * 1024 + 1), "big.jpg")
    with pytest.raises(ingest.UploadError, match="61 pages"):
        ingest.check(pdf_bytes("Short page.", pages=61), "long.pdf")


def test_failed_upload_leaves_nothing_behind(client, data):
    r = upload(client, ("good.pdf", pdf_bytes()), ("bad.jpg", b"nonsense"))
    assert r.status_code == 422 and "bad.jpg" in r.json()["error"]
    assert client.get("/api/assignments").json()["assignments"] == []
    assert list((data / "originals").iterdir()) == []


def test_embedded_pdf_text_is_exact(client, work):
    a = upload(client, ("essay.pdf", pdf_bytes())).json()
    work()
    page = client.get(f"/api/assignments/{a['id']}").json()["page_list"][0]
    assert page["method"] == "pdf-text" and " ".join(page["text"].split()) == ESSAY
    assert not any(w["u"] for w in page["reading"]["words"])


def test_scanned_pdf_and_multi_page_tiff_go_to_the_reader(client, work, fake_reader):
    scan = io.BytesIO()
    Image.open(io.BytesIO(picture("Scan"))).save(scan, "PDF")
    tiff = io.BytesIO()
    frames = [Image.open(io.BytesIO(picture(t))) for t in ("one", "two", "three")]
    frames[0].save(tiff, "TIFF", save_all=True, append_images=frames[1:])
    a = upload(client, ("scan.pdf", scan.getvalue()), ("pages.tif", tiff.getvalue())).json()
    work()
    assert [p["method"] for p in client.get(f"/api/assignments/{a['id']}").json()["page_list"]] == ["ocr"] * 4


def test_photo_location_data_is_not_kept_in_page_images(client, work, fake_reader, data):
    exif = Image.Exif()
    exif[0x010E] = "SECRET-NOTE"
    a = upload(client, ("photo.jpg", picture(fmt="JPEG", exif=exif))).json()
    work()
    page = client.get(f"/api/assignments/{a['id']}").json()["page_list"][0]
    served = client.get(f"/api/assignments/{a['id']}/pages/{page['id']}/image")
    assert served.status_code == 200 and b"SECRET-NOTE" not in served.content


def test_unusual_names():
    assert ingest.display_name("C:\\Users\\x\\日本語 essay.pdf") == "日本語 essay.pdf"
    assert ingest.display_name("") == "Untitled file" and len(ingest.display_name("a" * 400 + ".pdf")) < 125


def test_hidden_text_behind_a_scan_is_not_trusted():
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    def build(size):
        out = io.BytesIO()
        c = canvas.Canvas(out, pagesize=A4)
        c.drawImage(ImageReader(io.BytesIO(picture("A scanned page", (1240, 1754)))), 0, 0, *size)
        hidden = c.beginText(60, 780)
        hidden.setTextRenderMode(3)
        for n in range(20):
            hidden.textLine("these are words that a scanner app guessed and hid behind the picture")
        c.drawText(hidden)
        c.save()
        return out.getvalue()

    assert ingest.pdf_page(build(A4), 0)[1] == []                  # the picture fills the page: read it again
    assert len(ingest.pdf_page(build((200, 200)), 0)[1]) > 100     # a small illustration changes nothing
