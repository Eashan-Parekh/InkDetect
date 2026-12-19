import pytest
from conftest import pdf_bytes, upload


def test_answers_its_own_pages(client):
    assert client.get("/api/health").json()["ok"]


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1.evil.example", "", "192.168.1.5:8765", "localhost.evil.example:8765"])
def test_refuses_other_host_names(client, host):
    assert client.get("/api/health", headers={"host": host}).status_code == 403


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://127.0.0.1:9999", "http://localhost:3000"])
def test_refuses_other_origins(client, origin):
    assert client.get("/api/assignments", headers={"origin": origin}).status_code == 403
    assert client.post("/api/sources", json={"title": "a", "text": "b"}, headers={"origin": origin}).status_code == 403


def test_refuses_cross_site_requests_and_missing_header(client):
    assert client.get("/api/assignments", headers={"sec-fetch-site": "cross-site"}).status_code == 403
    client.headers.pop("x-inkdetect")
    assert client.post("/api/sources", json={"title": "a", "text": "b"}).status_code == 403
    assert upload(client, ("a.pdf", pdf_bytes())).status_code == 403


def test_never_grants_cross_origin_access(client):
    r = client.options("/api/assignments", headers={"origin": "https://evil.example", "access-control-request-method": "DELETE"})
    assert "access-control-allow-origin" not in r.headers
    assert "access-control-allow-origin" not in client.get("/api/health").headers


def test_security_headers(client):
    r = client.get("/api/health")
    assert "default-src 'none'" in r.headers["content-security-policy"] and "script-src 'self';" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/../backend/inkdetect/config.py", "/%2e%2e/%2e%2e/requirements.in", "/..%2f..%2fREADME.md", "/assets/../../package.json"])
def test_static_files_stay_inside_the_interface(client, path):
    r = client.get(path)
    assert "APP_VERSION" not in r.text and "fastapi" not in r.text and '"scripts"' not in r.text


def test_ids_cannot_escape_the_storage_folder(client):
    assert client.get("/api/assignments/..%2f..%2fetc/pages/x/image").status_code == 404
    assert client.delete("/api/assignments/..").status_code in (404, 405)


def test_hostile_names_and_text_are_stored_as_plain_data(client, work):
    name = '../../<img src=x onerror=alert(1)>"; rm -rf ~.pdf'
    r = upload(client, (name, pdf_bytes()), title="<script>alert(1)</script>")
    assert r.status_code == 201
    work()
    body = client.get(f"/api/assignments/{r.json()['id']}").json()
    assert body["title"] == "<script>alert(1)</script>"  # shown as text by the interface, never as HTML
    assert "<" not in body["files"][0]["display_name"] and "/" not in body["files"][0]["display_name"]


def test_logs_hold_no_student_details(client, work, caplog, data):
    caplog.set_level("DEBUG", logger="inkdetect")
    upload(client, ("Maria Gonzalez essay.pdf", pdf_bytes()), title="Maria essay", student="Maria Gonzalez")
    work()
    ours = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("inkdetect"))
    assert "Maria" not in ours and "library" not in ours and ours
