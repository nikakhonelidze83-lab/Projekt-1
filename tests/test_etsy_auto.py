import base64
import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml

from etsy_auto import auth
from etsy_auto.config import Config
from etsy_auto.etsy_api import BASE_URL, EtsyClient, EtsyError
from etsy_auto.generator import generate_from_template, slugify
from etsy_auto.products import discover_products, validate
from etsy_auto.publisher import PublishLog, publish_all

TEMPLATE = Path(__file__).resolve().parents[1] / "vorlagen" / "wochenplaner.yaml"


def make_cfg(tmp_path):
    return Config(api_keystring="key", api_shared_secret="secret", state_dir=tmp_path / "state")


def test_api_key_header_has_shared_secret(tmp_path):
    assert make_cfg(tmp_path).api_key_header == "key:secret"


def test_pkce_challenge_matches_verifier():
    verifier, challenge = auth.make_pkce_pair()
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert challenge == expected
    assert 43 <= len(verifier) <= 128


def test_auth_url_contains_pkce_and_scopes(tmp_path):
    url = auth.build_auth_url(make_cfg(tmp_path), "st", "ch")
    assert "code_challenge=ch" in url and "code_challenge_method=S256" in url
    assert "listings_w" in url and "client_id=key" in url


def test_user_id_from_token():
    assert auth.user_id_from_token("12345.abcdef") == 12345


def test_slugify_handles_umlauts():
    assert slugify("Wochenplaner Salbeigrün") == "wochenplaner-salbeigruen"


@pytest.fixture
def generated(tmp_path):
    out = tmp_path / "products"
    folders = generate_from_template(TEMPLATE, out)
    return out, folders


def test_generator_creates_valid_products(generated):
    out, folders = generated
    assert len(folders) == 3
    for folder in folders:
        assert (folder / "planer.pdf").read_bytes().startswith(b"%PDF")
        assert (folder / "titelbild.png").stat().st_size > 1000
    products = discover_products(out, {"taxonomy_id": 1, "quantity": 999})
    assert all(validate(p) == [] for p in products), [validate(p) for p in products]
    assert products[0].listing["quantity"] == 999


def test_generator_does_not_overwrite(generated):
    out, _ = generated
    assert generate_from_template(TEMPLATE, out) == []


def test_validate_catches_problems(tmp_path):
    folder = tmp_path / "kaputt"
    folder.mkdir()
    (folder / "product.yaml").write_text(
        yaml.safe_dump({"title": "x" * 141, "price": 0, "tags": ["a" * 21] + ["t"] * 13, "files": ["fehlt.pdf"]})
    )
    errors = " ".join(validate(discover_products(tmp_path)[0]))
    for snippet in ("Titel", "Preis", "Mehr als 13 Tags", "länger als 20", "taxonomy_id", "Kein Bild", "nicht gefunden"):
        assert snippet in errors


def fake_client():
    client = MagicMock()
    client.create_draft_listing.side_effect = [{"listing_id": i} for i in range(100, 200)]
    return client


def test_publish_draft_uploads_files_and_respects_limit(generated, tmp_path):
    out, _ = generated
    products = discover_products(out, {"taxonomy_id": 1})
    log = PublishLog(tmp_path / "state" / "published.json")
    client = fake_client()

    report = publish_all(products, client, 42, log, mode="draft", daily_limit=2)

    assert client.create_draft_listing.call_count == 2
    assert client.upload_file.call_count == 2 and client.upload_image.call_count == 2
    client.activate_listing.assert_not_called()
    assert sum("Tageslimit" in line for line in report) == 1
    assert log.count_today() == 2


def test_publish_live_activates_and_skips_known(generated, tmp_path):
    out, _ = generated
    products = discover_products(out, {"taxonomy_id": 1})
    log = PublishLog(tmp_path / "published.json")
    client = fake_client()
    publish_all(products, client, 42, log, mode="active", daily_limit=10)
    assert client.activate_listing.call_count == 3

    again = publish_all(products, client, 42, PublishLog(tmp_path / "published.json"), mode="active", daily_limit=10)
    assert all("schon hochgeladen" in line for line in again)


def test_dry_run_calls_nothing(generated, tmp_path):
    out, _ = generated
    report = publish_all(discover_products(out, {"taxonomy_id": 1}), None, 42, PublishLog(tmp_path / "p.json"), dry_run=True)
    assert len(report) == 3 and all("würde hochladen" in line for line in report)
    assert not (tmp_path / "p.json").exists()


def test_client_sends_headers_and_joins_tags():
    session = MagicMock()
    session.headers = {}
    session.request.return_value = MagicMock(status_code=201, content=b"{}", json=lambda: {"listing_id": 7})
    client = EtsyClient("key:secret", "tok", session=session)

    client.create_draft_listing(1, {"title": "T", "tags": ["a", "b"]})

    assert session.headers["x-api-key"] == "key:secret"
    assert session.headers["Authorization"] == "Bearer tok"
    method, url = session.request.call_args.args
    assert (method, url) == ("POST", f"{BASE_URL}/shops/1/listings")
    assert session.request.call_args.kwargs["data"]["tags"] == "a,b"
    assert session.request.call_args.kwargs["data"]["type"] == "download"


def test_client_raises_on_error():
    session = MagicMock()
    session.headers = {}
    session.request.return_value = MagicMock(status_code=400, text="bad", content=b"bad")
    with pytest.raises(EtsyError):
        EtsyClient("k:s", "t", session=session).activate_listing(1, 2)
