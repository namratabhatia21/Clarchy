# Security

## Reporting a vulnerability

Please report security problems privately, not in a public issue:

- on GitHub, from the repository's **Security** tab, **Report a vulnerability**, when it is
  offered; or
- by email to namratabhatia21@gmail.com, with "Clarchy security" in the subject.

Say what you found, where (a page of clarchy.com, a file, a workflow), how to reproduce it
and what an attacker could do with it.

## What is in scope

- clarchy.com and its previews on workers.dev;
- the code in this repository: the planner, the in-browser engine, the site and its
  build, the local web app (`clarchy serve`) and the MCP server;
- the GitHub Actions workflows.

Clarchy's own design and the risks it accepts are in the
[threat model](docs/threat-model.md).

## Supported versions

The `main` branch and what clarchy.com serves. Fixes are not back-ported to older
versions.
