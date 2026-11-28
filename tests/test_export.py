import json
import re

from clarchy import catalog
from clarchy.cli import main
from clarchy.export import (
    PYODIDE_BASE,
    SCRIPT_TAG,
    build_pages,
    build_site,
    engine_config,
    site_data,
    site_policy,
)

SAMPLE_IDS = [sample_id for sample_id, _title, _text in catalog.samples()]


def embedded_data(page: str) -> dict:
    match = re.search(r"window\.CLARCHY_DATA = (\{.*?\});</script>", page, re.S)
    assert match, "data script missing"
    return json.loads(match.group(1))


def site_data_file(folder) -> dict:
    """The data a multi-page export loads from assets/data.<hash>.js."""
    page = (folder / "index.html").read_text()
    name = re.search(r'<script src="/(assets/data\.[0-9a-f]{10}\.js)" defer></script>', page)
    assert name, "the page must load its data file"
    text = (folder / name.group(1)).read_text()
    return json.loads(text.removeprefix("window.CLARCHY_DATA = ").rstrip().removesuffix(";"))


def test_site_data_covers_patterns_samples_and_providers():
    data = site_data()
    keys = [*catalog.pattern_names(), *(f"sample:{s}" for s in SAMPLE_IDS)]
    assert set(data["designs"]) == {f"{k}.{p}" for k in keys for p in catalog.providers()}
    assert set(data["spec_index"].values()) == set(keys)
    assert set(data["pattern_yaml"]) == set(catalog.pattern_names())
    services = [c for c in catalog.capabilities().values() if c["tier"] != "external"]
    assert len(data["catalog"]["capabilities"]) == len(services)
    assert [s["id"] for s in data["samples"]] == SAMPLE_IDS


def test_recorded_runs_replay_the_whole_pipeline():
    data = site_data()
    for sample_id in SAMPLE_IDS:
        events = data["runs"][sample_id]["events"]
        done = [e["stage"] for e in events if e["type"] == "stage" and e["status"] == "done"]
        assert done == ["read", "understand", "design", "security", "toolchain", "workflows", "map"]
        result = events[-1]
        assert result["type"] == "result" and result["mode"] == "rules"
        # The front end finds the rendered design by the exact spec text of the run.
        assert data["spec_index"][result["spec_yaml"]] == f"sample:{sample_id}"


def test_single_file_build_is_self_contained():
    page = build_site()
    assert page.startswith("<!doctype html>")
    assert "/static/" not in page
    # Every page is in the file, linked by #hash.
    for key in ("plan", "examples", "example", "services", "howto", "about"):
        assert f'id="page-{key}"' in page
    assert 'data-routing="hash"' in page
    assert 'href="#howto"' in page and 'href="/how-to/"' not in page
    # One data script plus every app script, and embedded SVG never ends a script early.
    assert page.count("<script>") == page.count("</script>") == 10
    data = embedded_data(page)
    assert data["designs"]["rag-chatbot.aws"]["svg"].startswith("<svg")
    assert "official_icons" in data["meta"]
    assert data["clipboard_only"] is False  # GitHub Pages and similar allow downloads
    # Scripts keep their order: the data first, then core, workspace, pages and boot.
    order = [
        "window.CLARCHY_DATA",
        "const CA = ",
        "class Workspace",
        "const Plan = ",
        "(async function main()",
    ]
    positions = [page.index(marker) for marker in order]
    assert positions == sorted(positions)


def test_fragment_has_no_document_skeleton():
    page = build_site(fragment=True)
    assert page.startswith("<title>")
    for tag in ("<!doctype", "<html", "<head>", "<body>"):
        assert tag not in page.lower()
    assert embedded_data(page)["clipboard_only"] is True  # sandboxed hosts block downloads


def test_no_accounts_credits_or_pricing():
    """Clarchy is an open-source project: nothing asks who you are or counts what you plan."""
    page = build_site()
    for part in ("page-pricing", "signup", "limit-dialog", "waitlist", "credit-line", "account-"):
        assert part not in page, part


def test_fragment_export_keeps_drawings_inline(tmp_path):
    from clarchy.export import export_site

    # Fragment hosts can't serve extra files, so nothing is fetched separately.
    export_site(tmp_path, fragment=True, with_engine=False)
    data = embedded_data((tmp_path / "index.html").read_text())
    assert data["designs"] and "design_files" not in data
    assert not (tmp_path / "designs").exists() and not (tmp_path / "404.html").exists()


def test_single_file_export_needs_no_addresses(tmp_path):
    from clarchy.export import export_site

    # A Hugging Face static Space serves files as they are: one page, relative links.
    export_site(tmp_path, single=True, with_engine=False)
    page = (tmp_path / "index.html").read_text()
    assert page.startswith("<!doctype html>") and 'data-routing="hash"' in page
    assert 'href="/' not in page and 'src="/' not in page, "every link is relative or #hash"
    assert embedded_data(page)["designs"], "drawings are inline"
    assert (tmp_path / "fonts" / "archivo.woff2").exists()
    assert not (tmp_path / "designs").exists() and not (tmp_path / "404.html").exists()
    assert not list(tmp_path.glob("*/index.html")), "no page folders"


def test_api_base_build_embeds_no_demo_data():
    page = build_site(api_base="https://api.example.org/")
    assert 'window.CLARCHY_API_BASE = "https://api.example.org";' in page
    assert "CLARCHY_DATA" not in page.split("<script>", 2)[1].split("</script>")[0]
    assert len(page) < 400_000


def test_api_base_pages_load_the_address_from_a_file():
    """On a multi-page site the API address is a script file like the demo data, because
    the Content-Security-Policy blocks inline scripts."""
    files, designs = build_pages(api_base="https://api.example.org/")
    assert not designs
    (data,) = [text for name, text in files.items() if name.startswith("assets/data.")]
    assert data == 'window.CLARCHY_API_BASE = "https://api.example.org";\n'
    assert "<script>" not in files["index.html"]
    assert "script-src 'self';" in files["_headers"]


def test_index_scripts_are_all_found():
    from importlib import resources

    index = resources.files("clarchy").joinpath("static", "index.html").read_text()
    assert SCRIPT_TAG.findall(index) == [
        "core.js",
        "drafting.js",
        "workspace.js",
        "plan.js",
        "examples.js",
        "services.js",
        "blog.js",
        "howto.js",
        "app.js",
    ]


def test_export_site_cli(tmp_path):
    assert main(["export-site", "-o", str(tmp_path)]) == 0
    assert (tmp_path / "index.html").read_text().startswith("<!doctype html>")


def test_site_ships_the_in_browser_engine(tmp_path):
    import subprocess
    import sys
    import zipfile

    from clarchy.export import ENGINE_BUNDLE, PYODIDE_VERSION, export_site

    export_site(tmp_path)
    engine = site_data_file(tmp_path)["engine"]
    assert engine["bundle"] == ENGINE_BUNDLE
    assert (
        engine["pyodide"] == f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide.js"
    )
    names = zipfile.ZipFile(tmp_path / ENGINE_BUNDLE).namelist()
    assert "clarchy/browser.py" in names and "clarchy/data/prices/aws.yaml" in names
    assert "clarchy/data/icons/aws/Arch_AWS-Lambda_64.svg" in names
    assert not any("/static/" in n or "__pycache__" in n for n in names)

    # The bundle alone is enough to run the engine (as Pyodide will).
    unpacked = tmp_path / "engine"
    zipfile.ZipFile(tmp_path / ENGINE_BUNDLE).extractall(unpacked)
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "import clarchy, clarchy.browser as b;"
        "assert clarchy.__file__.startswith(sys.argv[1]);"
        "from clarchy import catalog;"
        "r = json.loads(b.design(catalog.pattern_text('rag-chatbot'), 'gcp'));"
        "a = json.loads(b.design(catalog.pattern_text('rag-chatbot'), 'aws'));"
        "print(r['ok'], r['body']['cost']['available'], a['body']['official_icons'])"
    )
    out = subprocess.run(
        [sys.executable, "-c", code, str(unpacked)], capture_output=True, text=True
    )
    assert out.stdout.strip() == "True True True", out.stderr


def test_full_site_keeps_designs_fonts_and_sharing_files_beside_the_page(tmp_path):
    from clarchy.export import design_file, export_site

    export_site(tmp_path, with_engine=False)
    page = (tmp_path / "index.html").read_text()
    data = site_data_file(tmp_path)
    # The drawings load on demand and the data is a cached file, so the page stays small
    # (about 200 KB of markup and text; inlined data would add megabytes).
    assert "designs" not in data and data["design_files"] is True
    assert "CLARCHY_DATA" not in page and len(page) < 210_000
    for key in data["spec_index"].values():
        for provider in catalog.providers():
            body = json.loads((tmp_path / "designs" / design_file(f"{key}.{provider}")).read_text())
            assert body["svg"].startswith("<svg")
    # Fonts are served with the site, under their licences.
    assert "fonts.googleapis" not in page and 'url("/fonts/archivo.woff2")' in page
    assert (tmp_path / "fonts" / "archivo.woff2").exists()
    assert (tmp_path / "fonts" / "LICENSE-archivo.txt").exists()
    # Search and link previews: the head keeps its description and sharing tags.
    assert '<meta name="description"' in page
    assert '<meta property="og:image" content="https://clarchy.com/og.png">' in page
    assert 'href="/apple-touch-icon.png"' in page and 'href="/favicon.ico"' in page
    assert (tmp_path / "favicon.ico").read_bytes()[:4] == b"\x00\x00\x01\x00"
    assert (tmp_path / "og.png").exists() and (tmp_path / "apple-touch-icon.png").exists()
    assert (tmp_path / "404.html").read_text().startswith("<!doctype html>")


def test_replay_only_build(tmp_path):
    from clarchy.export import ENGINE_BUNDLE, export_site

    export_site(tmp_path, with_engine=False)
    assert site_data_file(tmp_path)["engine"] is None
    assert not (tmp_path / ENGINE_BUNDLE).exists()


def test_coming_soon_build_writes_one_page_in_place_of_the_site(tmp_path, capsys):
    """While clarchy.com is paused (make site with CLARCHY_COMING_SOON=1) it serves one
    Coming soon page at every address; the code and the full site stay in the repository."""
    from pathlib import Path

    assert main(["export-site", "-o", str(tmp_path), "--coming-soon"]) == 0
    files = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()}
    assert {"index.html", "404.html", "robots.txt", "_headers", "favicon.ico"} <= files
    assert not any(f.endswith(".js") or f.startswith(("assets/", "examples/")) for f in files)
    assert "sitemap.xml" not in files, "no sitemap of pages that aren't served"
    page = (tmp_path / "index.html").read_text()
    assert (tmp_path / "404.html").read_text() == page, "every other address shows it too"
    assert '<h1><span class="sr-only">Clarchy is </span>Coming soon</h1>' in page
    assert "github.com" not in page, "no link away from the page while it is paused"
    # The legal notice every site published from France shows: publisher and host.
    assert "Namrata Bhatia, a private individual" in page
    assert "Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107" in page
    assert "<script" not in page and "—" not in page
    for ref in re.findall(r'(?:href="|url\(")(/[^"]+\.(?:woff2|ico|png))', page):
        assert (tmp_path / ref.lstrip("/")).is_file(), f"{ref} is referenced but not written"
    headers = (tmp_path / "_headers").read_text()
    assert "script-src 'none'" in headers and "frame-ancestors 'none'" in headers
    assert "Strict-Transport-Security: max-age=31536000" in headers
    make = (Path(__file__).parents[1] / "Makefile").read_text()
    assert "ifeq ($(CLARCHY_COMING_SOON),1)" in make
    assert "export-site -o site --coming-soon" in make


def test_the_policy_lets_pyodide_run_and_nothing_else_inline():
    """Scripts come from the site and from Pyodide's versioned folder only; 'wasm-unsafe-eval'
    lets Pyodide compile WebAssembly without allowing eval. Without the in-browser engine,
    the site's own scripts are all there is."""

    def directives(policy: str) -> dict[str, str]:
        return dict(part.strip().split(" ", 1) for part in policy.split(";"))

    engine = directives(site_policy(engine_config()))
    assert engine["script-src"].split() == ["'self'", "'wasm-unsafe-eval'", PYODIDE_BASE]
    assert PYODIDE_BASE.endswith("/full/") and "/v" in PYODIDE_BASE, "one version's folder"
    assert directives(site_policy(None))["script-src"] == "'self'"
    for policy in (engine, directives(site_policy(None))):
        assert policy["frame-ancestors"] == "'none'" and policy["object-src"] == "'none'"
        assert "unsafe-eval'" not in policy["script-src"].replace("'wasm-unsafe-eval'", "")
        assert "'unsafe-inline'" not in policy["script-src"]
        # The planner calls the model endpoint the visitor picks: Hugging Face or Ollama here.
        assert {"https:", "http://localhost:*"} <= set(policy["connect-src"].split())
