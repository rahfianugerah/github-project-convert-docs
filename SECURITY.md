# Security Policy

## Supported Versions

| Version | Security fixes |
| :- | :- |
| `0.1.0`, not yet released | <code style="color: yellow">Pending</code> |

No version has been released yet. `0.1.0` receives security fixes from the day it is released.

## Reporting a Vulnerability

**Never report a vulnerability in a public issue, a pull request, or a discussion.** Report it privately through GitHub private vulnerability reporting on `rahfianugerah/github-project-convert-docs`, with:

- What the vulnerability is, and where it is.
- The steps to reproduce it.
- The version or commit it affects.
- The impact you expect.

That repository is not published yet. This channel opens when the maintainer publishes it, with private vulnerability reporting switched on in its security settings.

Do not access, change, or delete data that is not yours while testing, and stop as soon as you have shown the issue.

## What Happens Next

| Step | Within |
| :- | :- |
| Acknowledgement of your report | 3 business days |
| An assessment, with a severity | 7 days |
| A fix or a mitigation for a critical or high finding | 30 days |
| A fix for a medium or low finding | The next release |

You are kept informed at every step, and credited in the release notes if you wish.

## Disclosure

Details are published only after a fix is released, or after 90 days, whichever comes first, on a date agreed with you.

## Out of Scope

- A finding that needs physical access to a device, or a device already compromised.
- Social engineering of anyone involved in the project.
- Denial of service by volume.
- A scanner's output with no demonstrated impact.

## Security Controls

Version `0.1.0` is still being built. These are the controls in the code today, and the controls of the document builder are added before the release. Each code is a requirement in `docs/SRS.md`.

| Control | Where it is enforced |
| :- | :- |
| **NFR-SEC-01, link check.** `--src` must be at most 300 printable ASCII characters with no whitespace. The owner and the repository must match explicit ASCII patterns in full, and nothing is percent-decoded. A link that fails is rejected before any request, and the link itself is never requested | `app/source.py` `parse_repo_url`, called first in `main.py` `main` |
| **NFR-SEC-02, two host lists, HTTPS only.** Only `api.github.com` receives API requests. Files and images may come only from an exact list of GitHub content hosts, which does not include `api.github.com`. Each URL that is sent must use `https` on the default port, with no user information, and its host must equal a listed name. TLS verification is never turned off | `app/settings.py` `API_HOSTS`, `CONTENT_HOSTS`; `app/client.py` `_check_url` |
| **NFR-SEC-03, redirects.** The HTTP client never follows a redirect on its own. The code follows at most 3, and checks each hop against the host list its request started on before sending it. A malformed `Location` is refused | `app/client.py` `_follow`, `_join`, `_send` |
| **NFR-SEC-04, time limits.** Each request gets 5 s to connect and 15 s per idle read. One 20 s deadline covers all of a request's hops, and it is checked before each hop and between body chunks | `app/client.py` `_send`, `_read_capped`; limits in `app/settings.py` |
| **NFR-SEC-05, size and count limits.** Bodies are streamed and counted after decoding, whatever `Content-Length` says. The limit is 5 MB for an API response and the caller's own limit for a file or an image. A response that lists more than one content coding is refused before it is decoded. No body is read on an error status. At most 30 requests go to `api.github.com` per client | `app/client.py` `_read_capped`, `_raise_for_status`, `_send`; limits in `app/settings.py` |
| **NFR-SEC-10, full names from GitHub, in part.** A full name GitHub returns must pass the same owner and repository patterns, or it is rejected. The readers that call this check, and the rest of this control, come in the next wave | `app/source.py` `parse_full_name` |
| **NFR-SEC-12, the token.** `GITHUB_TOKEN` is optional and read once, from the environment or from the gitignored `.env` at the project root, never from one in the working directory. Its format is checked before any request, and the error never shows the value. It is hidden from the settings' `repr`. A `401` is never retried without it | `app/settings.py` `Settings`, `load_settings`; `.gitignore`; `app/client.py` `_raise_for_status` |
| **NFR-SEC-12, no stray credential.** The token goes out as `Authorization: Bearer` only on requests to `api.github.com`, and is decided again for every hop. File and image requests carry no credential. No netrc, no stored cookie, and no proxy or certificate bundle from the environment is used | `app/client.py` `GitHubClient.__init__`, `_send` |
| **NFR-SEC-13, terminal output.** Only fixed messages are printed. An argument error prints only the usage line. Every error from the GitHub client is a fixed phrase or an integer status, and GitHub's error text is never read. An unexpected failure prints its exception class name only, with no traceback | `main.py` `_Parser.error`, the `__main__` block; the error classes in `app/client.py` |
| **NFR-SEC-16, dependencies.** Every direct dependency is pinned to a bounded range, and `requirements.lock` is a `pip freeze` of the tested environment. `pip-audit` runs locally against `requirements.lock` at each release, not in CI, and a high or critical finding in a direct dependency blocks the release. Playwright and its Chromium are upgraded at each release, because `pip-audit` does not check the bundled browser | `pyproject.toml`, `requirements.lock`, the release checklist |

## Accepted Risks

None accepted yet. <code style="color: yellow">Pending</code>: the maintainer's decision on one low finding from the wave 1 review, and two residual risks recorded before the release.

## Last Audit

2026-11-28, a review of wave 1 (F-001 and F-002), not yet a full-codebase audit. No critical or high finding is open, the one medium finding is fixed, and `pip-audit` found no known vulnerability in `requirements.lock`. Report: `report-security-engineer-to-qa-engineer-github-repo-to-document-20261128-17_47_02.md`. The first full audit runs before the `0.1.0` release.
