# Threat model: clarchy.com

**Status:** draft · **Owner:** Namrata Bhatia · **Date:** 2026-10-04

## 1. Scope

The public site clarchy.com and how it is built and deployed: the static pages, the
planner that runs in the visitor's browser, the third-party code and services the browser
uses, and the GitHub and Cloudflare pipeline that publishes it. Out of scope: the local
web app (`clarchy serve`) and the MCP server, which run on the user's own machine, and the
Hugging Face Space mirror, which Hugging Face serves.

## 2. Data flow

```mermaid
flowchart LR
  subgraph Browser["Visitor's browser (trust boundary)"]
    Page[Pages and scripts]
    Engine[Planner on Pyodide]
    Store[("localStorage: drafts, settings<br/>sessionStorage: model token")]
  end
  Visitor((Visitor)) -- brief, document --> Page
  Site[clarchy.com<br/>Cloudflare static assets] -- HTTPS: pages, scripts, data --> Page
  CDN[cdn.jsdelivr.net<br/>Pyodide, versioned folder] -- scripts, packages --> Engine
  PyPI[PyPI<br/>pypdf, pinned] -- wheel, for PDFs only --> Engine
  Engine -- brief + token, when the visitor picks a model --> Model[Model endpoint<br/>Hugging Face, other, or Ollama on localhost]
  Page <--> Store
  Page <--> Engine

  subgraph Build["Build and deploy (trust boundary)"]
    Repo[(GitHub repository)]
    Actions[GitHub Actions<br/>CI, Prices, Space, Pages]
    WB[Workers Builds]
  end
  Repo --> WB
  WB -- deploy --> Site
  Actions -- price books, commits --> Repo
  Prices[AWS and Azure price APIs] --> Actions
```

Briefs and documents never reach clarchy.com: there is no server code, database or form
that stores them. Text leaves the browser only for the model endpoint the visitor chooses.

## 3. Assumptions

- The site is static assets on a Cloudflare Worker with no Worker script, built by
  Workers Builds from the repository.
- Only the owner can push to the repository and change the Cloudflare account.
- The Cloudflare D1 database `clarchy` from the removed sign-up feature is empty and
  unused.

## 4. Threats and mitigations

Likelihood and impact: L, M, H.

**The pages and scripts (browser)**

| STRIDE | Threat | L | I | Mitigation |
|---|---|---|---|---|
| T, E | Script injected through a brief, an uploaded document or a URL runs on the page (XSS) | L | H | User text is set with `textContent`; diagram text is XML-escaped; JSON in pages escapes `<`; URL values only fill inputs or are checked against fixed lists. Checked with injection payloads. The Content-Security-Policy runs only the site's and Pyodide's scripts ([#13](https://github.com/namratabhatia21/Clarchy/pull/13)). |
| I | The model token is read by another script | L | M | Kept in sessionStorage for the tab only and sent only to the chosen endpoint; the CSP keeps other scripts out. |
| D | A huge or crafted document (zip bomb, entity expansion) | M | L | Limits on the upload, its unzipped size and its text; the XML parser fetches no external entities; it only affects the visitor's own tab. |
| T | Another site frames clarchy.com to trick clicks | L | L | `frame-ancestors 'none'` and `X-Frame-Options: DENY` ([#13](https://github.com/namratabhatia21/Clarchy/pull/13)). |

**Third-party code: Pyodide from jsDelivr, pypdf from PyPI**

| STRIDE | Threat | L | I | Mitigation |
|---|---|---|---|---|
| T | A compromised CDN or package serves malicious code that runs on the page | L | H | Pyodide from one versioned folder, which the CSP names; pypdf pinned to one version ([#14](https://github.com/namratabhatia21/Clarchy/pull/14)). Residual risk accepted for now: no Subresource Integrity, because Pyodide loads its own files. Re-evaluate if Pyodide is self-hosted on clarchy.com. |

**The model endpoint**

| STRIDE | Threat | L | I | Mitigation |
|---|---|---|---|---|
| I | The brief goes to a third party | M | M | Only when the visitor picks a model and enters a token; the Plan page and Privacy page say where it goes. |
| T | Prompt injection in a document steers the model's answer | M | L | The answer is a spec checked against the schema and the capability catalog, then shown as text; it cannot run code or reach other visitors. |

**Build and deploy: GitHub, Actions, Workers Builds**

| STRIDE | Threat | L | I | Mitigation |
|---|---|---|---|---|
| T, E | A compromised action or dependency steals a secret (Cloudflare, Hugging Face, Google Cloud) | L | H | Workflows declare their permissions; the third-party action that holds the Cloudflare token is pinned to a commit ([#14](https://github.com/namratabhatia21/Clarchy/pull/14)); secrets are used only on the default branch or by hand; forks' pull requests get no secrets. |
| T | A malicious price API response ends up in the repository | L | L | Price books are parsed as data (YAML `safe_load`), never run. |
| S, R | Someone pushes to `main` with stolen credentials | L | H | Owner-only access. To do: two-factor sign-in everywhere and branch protection on `main` (section 7). |

## 5. Abuse cases

- *As an attacker, I want to plant a script in a brief so that it runs for other
  visitors.* Not possible: nothing a visitor types is stored or shown to anyone else.
- *As an attacker, I want a link that runs a script on clarchy.com.* URL values are never
  written as HTML, and the CSP blocks inline and foreign scripts.
- *As an attacker, I want to publish my own code on clarchy.com.* This needs the owner's
  GitHub or Cloudflare access; see section 7.

## 6. Decision log

- The CSP lets the page call any HTTPS address and localhost, because the planner calls
  the model endpoint the visitor chooses, including Ollama on localhost; scripts, not
  connections, are restricted.
- HSTS is sent without `includeSubDomains` or `preload` until every subdomain is known to
  serve HTTPS.

## 7. Action items

| Item | Owner | Status |
|---|---|---|
| Security headers and CSP | Namrata (merge) | [#13](https://github.com/namratabhatia21/Clarchy/pull/13) in review |
| Pin pypdf and the Cloudflare action; read-only CI token | Namrata (merge) | [#14](https://github.com/namratabhatia21/Clarchy/pull/14) in review |
| Security baseline in every design Clarchy draws | Namrata (merge) | [#15](https://github.com/namratabhatia21/Clarchy/pull/15) in review |
| Two-factor sign-in on GitHub, Cloudflare and Hugging Face | Namrata | to check |
| Branch protection on `main`: pull request and green CI required | Namrata | to do |
| Turn on private vulnerability reporting (Settings → Security) | Namrata | to do |
| Delete the unused D1 database `clarchy` | Namrata | to do |
| Give each API token only the permissions its job needs | Namrata | to check |
| Consider serving Pyodide from clarchy.com, then add integrity checks | Namrata | idea |
