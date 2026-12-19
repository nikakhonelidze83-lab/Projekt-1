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


# --- Gemeinsamer Etsy-Login für alle Werkzeuge ------------------------------


def test_ein_login_deckt_alle_werkzeuge_ab(tmp_path):
    url = auth.build_auth_url(make_cfg(tmp_path), "st", "ch")
    for scope in ("listings_r", "listings_w", "shops_r", "transactions_r"):
        assert scope in url


def test_token_ordner_liegt_immer_im_hauptordner(tmp_path, monkeypatch):
    from etsy_auto.config import PROJEKT_ORDNER, load_config

    monkeypatch.setenv("ETSY_KEYSTRING", "k")
    monkeypatch.setenv("ETSY_SHARED_SECRET", "s")
    monkeypatch.chdir(tmp_path)  # z. B. aus etsy_auswertung/ gestartet
    assert load_config().state_dir == PROJEKT_ORDNER / "state"


def test_erneuerter_token_behaelt_refresh_token(tmp_path):
    store = auth.TokenStore(tmp_path / "tokens.json")
    store.save({"access_token": "1.a", "refresh_token": "r1", "expires_in": 3600})
    store.save({"access_token": "1.b", "expires_in": 3600})
    assert store.load()["refresh_token"] == "r1"


def test_alle_seiten_blaettert_bis_zum_ende():
    session = MagicMock()
    session.headers = {}
    seiten = [{"results": [{"i": n} for n in range(100)]}, {"results": [{"i": 100}]}]
    session.request.side_effect = [MagicMock(status_code=200, content=b"x", json=lambda s=s: s) for s in seiten]
    ergebnis = EtsyClient("k:s", "t", session=session).get_transactions(7)
    assert len(ergebnis) == 101
    assert session.request.call_args_list[1].kwargs["params"]["offset"] == 100


def test_bundles_nutzen_den_gemeinsamen_client():
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from etsy_bundles.api import EtsyClient as BundleClient

    etsy = MagicMock()
    client = BundleClient(etsy, 42)
    client.aktive_listings()
    client.entwurf_anlegen({"title": "x"})
    etsy.get_listings.assert_called_once_with(42, "active")
    etsy.create_draft_listing.assert_called_once_with(42, {"title": "x"})


def test_refresh_token_aus_umgebung_fuer_github_actions(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path)
    monkeypatch.setenv("ETSY_REFRESH_TOKEN", "r-env")
    gesehen = {}

    def fake_refresh(c, rt):
        gesehen["rt"] = rt
        auth.TokenStore(c.state_dir / "tokens.json").save({"access_token": "7.neu", "refresh_token": "r2", "expires_in": 3600})
        return auth.TokenStore(c.state_dir / "tokens.json").load()

    monkeypatch.setattr(auth, "refresh", fake_refresh)
    assert auth.get_access_token(cfg) == "7.neu"
    assert gesehen["rt"] == "r-env"
    assert auth.TokenStore(cfg.state_dir / "tokens.json").load()["refresh_token"] == "r2"


def test_login_per_link_loest_adresse_ein(tmp_path, monkeypatch):
    cfg = Config(api_keystring="key", api_shared_secret="sec", state_dir=tmp_path)
    url = auth.start_link_login(cfg)
    assert "code_challenge=" in url
    import json
    saved = json.loads((tmp_path / "pending_login.json").read_text())

    calls = {}

    def fake_post(url, data, timeout):
        calls.update(data)
        resp = MagicMock()
        resp.json.return_value = {"access_token": "123.abc", "refresh_token": "r", "expires_in": 3600}
        return resp

    monkeypatch.setattr(auth.requests, "post", fake_post)
    redirected = f"http://localhost:3003/callback?code=XYZ&state={saved['state']}"
    token = auth.finish_link_login(cfg, redirected)
    assert token["access_token"] == "123.abc"
    assert calls["code"] == "XYZ" and calls["code_verifier"] == saved["verifier"]
    assert not (tmp_path / "pending_login.json").exists()
    assert (tmp_path / "tokens.json").exists()


def test_login_per_link_prueft_state(tmp_path):
    cfg = Config(api_keystring="key", api_shared_secret="sec", state_dir=tmp_path)
    auth.start_link_login(cfg)
    with pytest.raises(SystemExit):
        auth.finish_link_login(cfg, "http://localhost:3003/callback?code=XYZ&state=falsch")
