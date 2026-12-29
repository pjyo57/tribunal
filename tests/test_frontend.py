from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from conftest import CASE_ID

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"


def _client(synthetic_asset_dir: Path, tmp_path: Path) -> TestClient:
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "frontend_test.db",
    )
    return TestClient(app)


def test_root_serves_tribunal_frontend(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        body = response.text
        assert "Tribunal" in body
        assert "One case. Seven perspectives. Your judgment." in body
        assert 'href="/styles.css"' in body
        assert 'src="/app.js"' in body


def test_css_and_javascript_static_routes(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        css = client.get("/styles.css")
        assert css.status_code == 200
        assert "text/css" in css.headers["content-type"]
        assert "--bg" in css.text

        script = client.get("/app.js")
        assert script.status_code == 200
        assert "javascript" in script.headers["content-type"]
        assert "Convene the Tribunal" in script.text
        assert "/api/runs" in script.text
        assert "innerHTML" not in script.text


def test_frontend_has_live_access_token_input() -> None:
    html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    script = (FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
    assert 'id="live-access-token-input"' in html
    assert "X-Tribunal-Live-Access" in script
    assert "synthetic" not in html
    assert "synthetic" not in script


def test_frontend_is_generic_and_does_not_embed_case_data() -> None:
    html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    script = (FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
    for content in (html, script):
        assert "TRB-JS-001" not in content
        assert "Jon Snow" not in content
        assert "Daenerys" not in content
        assert "F-01" not in content
        assert "Kant" not in content
        assert "Mill" not in content
        assert "Arendt" not in content


def test_api_and_docs_remain_available(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/cases").status_code == 200
        assert client.get(f"/api/cases/{CASE_ID}").status_code == 200
        assert client.get("/docs").status_code == 200
        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        assert "/api/runs" in openapi.json()["paths"]


def test_private_assets_and_unintended_files_are_not_served(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    exposed_paths = [
        "/assets/private/cases/trb-js-001/charge_sheet.json",
        "/assets/private/advocates/trb-js-001/jon_snow.json",
        "/assets/source/case_asset_pack.txt",
        "/assets/private/formats/judge_output_format.json",
        "/data/tribunal.db",
        "/frontend/index.html",
        "/app/main.py",
        "/static/../assets/private/cases/trb-js-001/charge_sheet.json",
    ]
    with _client(synthetic_asset_dir, tmp_path) as client:
        for path in exposed_paths:
            response = client.get(path)
            assert response.status_code == 404, path
