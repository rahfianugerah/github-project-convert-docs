# SRS: GitHub Project Convert Docs

![Status](https://img.shields.io/badge/Status-WIP-D29922)

The numbered requirements GitHub Project Convert Docs must meet, each written so a tester can check it on its own. It exists so that every change names the requirement it serves, and **every requirement is true or false on the day it ships**.

| Field | Value |
| :- | :- |
| Derived from | [PRD.md](PRD.md), approved 2026-11-28 |
| Date | 28 November 2026 |
| Status | <code style="color: green">Approved</code> by the CTO on 2026-11-28 |

## Table of Contents

1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [Specific Requirements](#3-specific-requirements)

## 1. Introduction

### 1.1 Purpose

This document lists what GitHub Project Convert Docs must do, as numbered requirements. The owner approves it. Engineers cite its codes in commits, QA cites them in tests, and reviewers check a change against them.

The CTO decided every open question on 2026-11-28, recorded as D1 to D16 in [PLAN.md](PLAN.md), so no requirement waits on a decision. Two checks wait on a verification, each marked <code style="color: yellow">Needs Verification</code>: Chromium's sandbox in the Linux container of NFR-PORT-01, and LinkedIn's limits in NFR-SHARE-01.

### 1.2 Scope

GitHub Project Convert Docs is a command-line script. Given the link of a public GitHub repository, it reads the repository's identity, README, contributing guide, code of conduct, license, security policy, releases, and packages from GitHub, and writes one A4 PDF and one JPG per page that open and share without GitHub.

- **Inside the boundary:** checking the link, reading GitHub, fetching the images the files show, rendering the document in a local Chromium, and writing the PDF and its page images.
- **Outside the boundary:** GitHub itself, its content hosts, the viewer that opens the files, and LinkedIn or any other platform the owner uploads them to.

### 1.3 Definitions and Acronyms

| Term | Meaning |
| :- | :- |
| Link | The value of `--src`: the address of a GitHub repository as copied from a browser |
| Owner | The GitHub user or organization a repository belongs to, the first segment of its path |
| Community files | The repository's CONTRIBUTING, CODE_OF_CONDUCT, and SECURITY files |
| Inherited file | A community file the repository lacks, taken from its owner's public `<owner>/.github` repository, per FR-COMM-02 |
| Document | The PDF and the page images one run writes |
| Cover | The document's first page, per FR-ID-01 to FR-ID-04 |
| At a glance | The document's second page, listing each kind of content and its status, per FR-GLANCE-01 and FR-GLANCE-02 |
| Section | One part of the document after At a glance: About, Releases, Packages, Contributing, Code of Conduct, Security Policy, or License |
| Release | A published GitHub release of the repository. A draft release is not public and is never read |
| Package | A package GitHub Packages lists as published from the repository, such as a container image or an npm package |
| Token | A GitHub access token. Optional, read from `GITHUB_TOKEN`, per FR-AUTH-02 |
| Allowed host | A host on one of the two lists of NFR-SEC-02: the API list, which is `api.github.com` alone, and the content list, which holds GitHub's content and image hosts |
| Output folder | `output/` at the project root, beside `main.py`, whatever the working directory |
| GFM | GitHub Flavored Markdown, the Markdown dialect GitHub renders |
| SPDX identifier | The short standard name of a license, such as `MIT` or `Apache-2.0` |

### 1.4 References

- [PRD.md](PRD.md), the problem and the non-goals
- [PLAN.md](PLAN.md), the features, the waves, and the decisions
- GitHub REST API, repositories: `https://docs.github.com/en/rest/repos/repos`
- GitHub REST API, repository contents and README: `https://docs.github.com/en/rest/repos/contents`
- GitHub REST API, licenses: `https://docs.github.com/en/rest/licenses/licenses`
- GitHub REST API, releases: `https://docs.github.com/en/rest/releases/releases`
- GitHub REST API, packages: `https://docs.github.com/en/rest/packages/packages`
- Permissions for GitHub Packages, the classic token `read:packages` needs: `https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages`
- GitHub REST API rate limits: `https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api`
- Default community health files: `https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file`
- GitHub Flavored Markdown specification: `https://github.github.com/gfm/`
- Playwright for Python, Docker and Chromium's sandbox: `https://playwright.dev/python/docs/docker`
- LinkedIn's limits for a document post, from third-party sources, since LinkedIn's own page was not checked: `https://adaptlypost.com/blog/linkedin-document-post` and `https://support.agorapulse.com/en/articles/8772908-can-i-publish-documents-to-linkedin` <code style="color: yellow">Needs Verification</code>

## 2. Overall Description

### 2.1 Product Perspective

A standalone script with no database and no server, run on the owner's own machine. It reads GitHub's REST API and GitHub's content hosts, renders the document in a local Chromium that runs offline, and writes the PDF and its page images. The owner then uploads them by hand.

```mermaid
flowchart LR
  O["Owner"] -->|"python main.py --src"| S["main.py"]
  S --> A[("GitHub REST API, the API list")]
  S --> R[("GitHub content hosts, the content list")]
  S --> C["Local Chromium, offline"]
  C --> F["output/ PDF and page images"]
  F -->|"uploaded by hand"| L["LinkedIn or any platform"]
  L --> P["Public readers"]
```

### 2.2 Product Functions

| No | Function | Requirements | Traces to |
| :-: | :- | :- | :- |
| 1 | One command with one flag, the link check, and failure handling | FR-CLI, FR-URL, FR-FAIL, FR-AUTH | PRD What Is Built, item 1 |
| 2 | Project identity and the At a glance page | FR-ID, FR-GLANCE | PRD What Is Built, item 2 |
| 3 | README | FR-README, FR-MD | PRD What Is Built, item 3 |
| 4 | Community files | FR-COMM, FR-MD | PRD What Is Built, item 4 |
| 5 | License | FR-LIC, FR-GLANCE-02 | PRD What Is Built, item 5 |
| 6 | Releases | FR-REL, FR-MD | PRD What Is Built, item 6 |
| 7 | Packages | FR-PKG | PRD What Is Built, item 7 |
| 8 | A document that shares anywhere | FR-OUT, NFR-SHARE, NFR-READ, NFR-PORT, NFR-PERF | PRD What Is Built, item 8 |
| 9 | Safe handling of untrusted repositories | NFR-SEC | PRD What Is Built, item 9 |
| 10 | A project a stranger can set up and maintain | NFR-DOC, NFR-MAINT, NFR-REL | PRD Success Measure, item 1 |

### 2.3 User Characteristics

| Group | Access | Familiarity |
| :- | :- | :- |
| Owners who share | Run the script on their own machine | Know GitHub and can run one command in a terminal with Python 3.13. Read only the README |
| Public readers | Read the document wherever it was posted | Need no GitHub account and no technical knowledge. Often read on a phone |
| Contributors | Pull requests, if the repository is published | Know Python and Git |
| CTO | Approves requirements, decides the open decisions, pushes | Knows the whole system |

### 2.4 Constraints

The external limits are in the PRD's Constraints section. Four shape the requirements below directly:

- GitHub's REST API answers 60 unauthenticated requests per hour from one IP address, so a run's request count is capped, per NFR-PERF-02.
- The command takes exactly one flag, so every choice a flag would carry, such as the format, the page size, and the output folder, is fixed in these requirements.
- The content is written by strangers, so every file, image, and release note is untrusted input, per NFR-SEC.
- The PDF has to fit what LinkedIn accepts, per NFR-SHARE-01.

### 2.5 Assumptions and Dependencies

- GitHub's REST API and content hosts are reachable. When they are not, the run stops with a message and writes no document, per FR-FAIL-03.
- GitHub keeps the response fields the script reads. A removed field breaks the section that uses it until the script is changed.
- GitHub's packages API answers only a request carrying a classic token with `read:packages`. Without one, the packages are not checked, per FR-PKG-03.
- Playwright's Chromium is installed, per FR-FAIL-09, and its sandbox can start on the machine, per NFR-SEC-08. A Linux host that blocks the sandbox cannot run the script.
- The owner has Python 3.13 on the path, and a PDF viewer or an image viewer.
- LinkedIn keeps accepting a PDF inside a document post.

## 3. Specific Requirements

### 3.1 Functional Requirements

Priority is `Must` or `Should`. A release is not done while any `Must` row is unmet. A status moves at each wave close: `Done` once QA passes the whole requirement, and `Partial` once QA passes the part a closed wave builds, while a later feature or the release check builds the rest, per the Acceptance column of [PLAN.md](PLAN.md). Waves 1 and 2 closed on 2026-11-28.

#### Command Line

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-CLI-01 | `python main.py --src="<link>"` with a valid link to a public repository writes the document, prints one final line naming the PDF's path and the number of page images, and exits with code 0 | Must | <code style="color: green">Done</code> |
| FR-CLI-02 | The script accepts no option other than `--src`, apart from `--help`, which prints the usage line and exits with code 0. Any other option or a positional argument prints the usage line and exits with code 2, without a network request | Must | <code style="color: green">Done</code> |
| FR-CLI-03 | A missing `--src`, or an empty value, prints the usage line and exits with code 2, without a network request | Must | <code style="color: green">Done</code> |
| FR-CLI-04 | After the link passes FR-URL-01, the script prints one line, `Reading <owner>/<repo> from GitHub`, before its first request | Should | <code style="color: green">Done</code> |

#### Link Check

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-URL-01 | A link is accepted when its scheme is `https`, `http`, or absent, its host is `github.com` or `www.github.com` in any letter case, and its first two path segments are a valid owner and repository name | Must | <code style="color: green">Done</code> |
| FR-URL-02 | Anything after the repository name is ignored: a trailing `/`, a `.git` suffix, a further path such as `/tree/main`, a query string such as `?tab=readme-ov-file`, and a fragment | Must | <code style="color: green">Done</code> |
| FR-URL-03 | Any other link prints `error: --src must be a GitHub repository link, such as https://github.com/<owner>/<repo>` and exits with code 2, without a network request. That covers another host (including `gist.github.com`, `raw.githubusercontent.com`, and `github.com.example.com`), a port, user information before the host, any other scheme, a missing repository segment, an owner that is not 1 to 39 letters, digits, or single hyphens with no hyphen at either end, and a repository name that is not 1 to 100 letters, digits, `.`, `-`, or `_`, or is `.` or `..` | Must | <code style="color: green">Done</code> |
| FR-URL-04 | A link to a repository GitHub reports as renamed or transferred produces the document of the repository it now points to, under its current name | Should | <code style="color: green">Done</code> |

#### Failure Handling

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-FAIL-01 | A repository GitHub reports as missing, private, internal, or disabled prints `error: repository <owner>/<repo> was not found or is not public` and exits with code 1 | Must | <code style="color: green">Done</code> |
| FR-FAIL-02 | When GitHub reports its rate limit is reached, the script prints `error: GitHub rate limit reached, try again after <HH:MM>`, with the reset time in the machine's local time, and exits with code 1. When no token was used, the line ends with `, or set GITHUB_TOKEN to raise the limit` | Must | <code style="color: green">Done</code> |
| FR-FAIL-03 | A network failure, a timeout, or a GitHub server error prints `error: could not reach GitHub (<reason>), try again later` and exits with code 1. `<reason>` comes from a fixed set the code defines, such as `timeout`, `connection failed`, or `server error 502`, and is never text from GitHub or an exception message, per NFR-SEC-12 and NFR-SEC-13 | Must | <code style="color: green">Done</code> |
| FR-FAIL-04 | Every failure in FR-CLI-02, FR-CLI-03, FR-URL-03, FR-FAIL-01 to FR-FAIL-03, FR-FAIL-08 to FR-FAIL-14, NFR-SEC-05, NFR-SEC-08, NFR-SEC-12, NFR-SEC-14, and NFR-SEC-15 prints one line on standard error and no Python traceback | Must | <code style="color: green">Done</code> |
| FR-FAIL-05 | Any other error prints `error: unexpected failure (<error type>), please report it` on standard error and exits with code 1. `<error type>` is the exception's class name only, per NFR-SEC-12 | Must | <code style="color: green">Done</code> |
| FR-FAIL-06 | A section is left out as absent only when GitHub confirms the file does not exist. Any other failure to read the repository, a community file, the license, or the releases stops the run under FR-FAIL-01 to FR-FAIL-03. Packages are the one exception, per FR-PKG-03 | Must | <code style="color: green">Done</code> |
| FR-FAIL-07 | A run that fails writes no document, and leaves an earlier document for the same repository unchanged | Must | <code style="color: green">Done</code> |
| FR-FAIL-08 | When GitHub rejects the token with a 401, the script prints `error: GITHUB_TOKEN was rejected by GitHub, fix it or remove it` and exits with code 1, without retrying the request with no token | Must | <code style="color: green">Done</code> |
| FR-FAIL-09 | When Playwright's Chromium is not installed, the script prints `error: Chromium is not installed, run: playwright install chromium` and exits with code 1 | Must | <code style="color: green">Done</code> |
| FR-FAIL-10 | A public repository with no commits prints `error: repository <owner>/<repo> is empty` and exits with code 1 | Should | <code style="color: green">Done</code> |
| FR-FAIL-11 | When a body or the request count reaches its limit in NFR-SEC-05, the script prints `error: GitHub's answer is over a size or request limit of this tool` and exits with code 1. An image over a limit falls under FR-MD-03, and a file or release note under FR-MD-07, instead | Must | <code style="color: green">Done</code> |
| FR-FAIL-12 | When Chromium cannot start with its sandbox, the script prints `error: Chromium could not start with its sandbox` and exits with code 1, never retrying without the sandbox, per NFR-SEC-08 | Must | <code style="color: green">Done</code> |
| FR-FAIL-13 | When rendering passes 120 s, the script prints `error: rendering the document took over 120 s` and exits with code 1, per NFR-SEC-04 | Must | <code style="color: green">Done</code> |
| FR-FAIL-14 | When the output folder, or a file in it, leads outside `output/` through a symlink or a junction, the script prints `error: the output folder leads outside output/ through a link` and exits with code 1, per NFR-SEC-14 | Must | <code style="color: green">Done</code> |

#### Project Identity

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-ID-01 | The cover shows the repository's full name as `<owner>/<repo>`, its description, its link `https://github.com/<owner>/<repo>` as visible text, and the date the document was generated, in UTC as `YYYY-MM-DD`. An empty description shows `No description provided.` | Must | <code style="color: green">Done</code> |
| FR-ID-02 | The cover shows the repository's topics, and one line of facts: its primary language, its license name, its latest release's tag and date, the date of its last push, its stars, and its forks. A fact GitHub does not give, such as a missing language or no release, is left out of the line | Should | <code style="color: green">Done</code> |
| FR-ID-03 | The cover shows `Archived` when GitHub marks the repository archived, and `Fork of <owner>/<repo>` naming its parent when it is a fork | Should | <code style="color: green">Done</code> |
| FR-ID-04 | The cover shows the repository's homepage as visible text when it has one. It is a link only when its scheme is `http` or `https`, per NFR-SEC-07 | Should | <code style="color: green">Done</code> |

#### At a Glance

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-GLANCE-01 | The second page, At a glance, lists README, Releases, Packages, Contributing, Code of Conduct, Security policy, and License, each with exactly one status: `Included`, `Not provided`, `Inherited from <owner>/.github`, `None published`, or `Not checked`, per FR-README-03, FR-COMM-02, FR-COMM-03, FR-LIC-03, FR-REL-04, FR-PKG-02, and FR-PKG-03 | Must | <code style="color: green">Done</code> |
| FR-GLANCE-02 | When GitHub identifies the license and publishes its terms, At a glance shows GitHub's summary of it under Permissions, Conditions, and Limitations, taken from GitHub's license data and never written by the script, per D8 | Should | <code style="color: green">Done</code> |

#### README

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-README-01 | The About section shows the file GitHub selects as the repository's README on its main page, rendered per FR-MD | Must | <code style="color: green">Done</code> |
| FR-README-02 | A README, community file, or license file in a format GitHub renders, Markdown, reStructuredText, AsciiDoc, or Org, shows as GitHub renders it. Any other format, such as plain text, shows as preformatted plain text | Should | <code style="color: green">Done</code> |
| FR-README-03 | A repository with no README shows `Not provided` for README in At a glance, and the About section is left out | Must | <code style="color: green">Done</code> |

#### Community Files

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-COMM-01 | After the cover and At a glance, the sections come in this order: About, from the README; Releases; Packages; Contributing; Code of Conduct; Security Policy; License. Each starts on a new page, and a section whose content is absent is left out, leaving no blank page | Must | <code style="color: green">Done</code> |
| FR-COMM-02 | Each community file is the file named `CONTRIBUTING`, `CODE_OF_CONDUCT`, `CODE-OF-CONDUCT`, or `SECURITY`, in any letter case, with no extension or one extension, found first in `.github/`, then the repository root, then `docs/`. When the repository has none of a kind, the file of that kind in the owner's public `<owner>/.github` repository, found in the same order, is used, and its section and its At a glance row say `Inherited from <owner>/.github`, per D10. A license is never inherited | Must | <code style="color: green">Done</code> |
| FR-COMM-03 | A community file that neither the repository nor its owner's public `.github` repository has shows `Not provided` in At a glance, and its section is left out | Must | <code style="color: green">Done</code> |

#### License

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-LIC-01 | The License section, the document's last, shows the license name and its SPDX identifier as GitHub detects them, such as `MIT License (MIT)`, and the link to the license file | Must | <code style="color: green">Done</code> |
| FR-LIC-02 | A license file GitHub cannot identify shows `License not identified by GitHub` and the link to the file | Must | <code style="color: green">Done</code> |
| FR-LIC-03 | A repository with no license file shows `Not provided` for License in At a glance, and the License section is left out | Must | <code style="color: green">Done</code> |
| FR-LIC-04 | The License section shows the license file's full text after its name, per FR-README-02 and D8 | Should | <code style="color: green">Done</code> |

#### Releases

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-REL-01 | The Releases section lists the 5 most recent published releases, per D9, newest first, each with its name (its tag when it has no name), its tag, its publish date as `YYYY-MM-DD`, and the label `Pre-release` when GitHub marks it so | Must | <code style="color: green">Done</code> |
| FR-REL-02 | Each listed release shows its release notes, rendered per FR-MD, or `No release notes.` when they are empty | Must | <code style="color: green">Done</code> |
| FR-REL-03 | When the repository has more published releases than are listed, a final line states how many more there are and links to `https://github.com/<owner>/<repo>/releases`. Drafts are never counted | Should | <code style="color: green">Done</code> |
| FR-REL-04 | A repository with no published release shows `None published` for Releases in At a glance, and the Releases section is left out | Must | <code style="color: green">Done</code> |
| FR-REL-05 | Each listed release shows its assets, each with its file name and its size, such as `app.zip 2.4 MB` | Should | <code style="color: green">Done</code> |

#### Packages

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-PKG-01 | The Packages section lists every public package GitHub Packages shows as published from the repository, per D11 and NFR-SEC-11, each with its name, its type, such as `container` or `npm`, its number of versions, and its link on GitHub | Must | <code style="color: yellow">Partial</code> |
| FR-PKG-02 | When the packages were checked and the repository publishes none, At a glance shows `None published` for Packages, and the Packages section is left out | Must | <code style="color: green">Done</code> |
| FR-PKG-03 | When no token is set, or GitHub refuses the packages request with a 403, At a glance shows `Not checked` for Packages, the Packages section is left out, standard error gets one line, `note: packages were not checked, GitHub lists them only for a classic token with read:packages`, and the run still writes the document and exits with code 0, per D4 | Must | <code style="color: green">Done</code> |
| FR-PKG-04 | Packages are never shown as `None published` when they were not checked | Must | <code style="color: green">Done</code> |

#### Markdown Rendering

These apply to every section rendered from GitHub's HTML: the README, the community files, a markup license, and the release notes.

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-MD-01 | GFM renders as formatted text: headings, emphasis, ordered, unordered, and task lists, tables, block quotes, alerts, fenced code, links, and images | Must | <code style="color: green">Done</code> |
| FR-MD-02 | A relative link resolves to `https://github.com/<owner>/<repo>/blob/<default branch>/<path>`, and a relative image to the raw file in the same folder on the default branch. A path starting with `/` counts from the repository root | Must | <code style="color: green">Done</code> |
| FR-MD-03 | An image that is not shown, because its host is not on the content list of NFR-SEC-02, it exceeds a limit in NFR-SEC-04, NFR-SEC-05, or NFR-SEC-09, it cannot be fetched, or its format is not supported, is replaced by its alt text and its link. The run continues | Must | <code style="color: green">Done</code> |
| FR-MD-04 | The layout HTML GitHub keeps in a rendered README shows as GitHub shows it: `align` on `p` and `div`, `img` with `width` and `height`, `a`, `br`, `details` with `summary` shown expanded, and `picture` shown through its fallback `img` | Should | <code style="color: green">Done</code> |
| FR-MD-05 | No text is cut off at a page edge. A code line or a table wider than the page wraps or scales to fit the page width | Must | <code style="color: green">Done</code> |
| FR-MD-06 | A link in the PDF opens its target when clicked | Should | <code style="color: green">Done</code> |
| FR-MD-07 | A file or release note larger than the limit in NFR-SEC-05 is not rendered. Its section shows `This file is too large to include. Read it on GitHub:` and its link | Must | <code style="color: green">Done</code> |
| FR-MD-08 | A Mermaid, GeoJSON, STL, or math block, which GitHub draws with JavaScript, shows as its source in a code box labelled with its kind, such as `Diagram (Mermaid source)` | Should | <code style="color: green">Done</code> |

#### Output

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-OUT-01 | One run writes the document into `output/<owner>-<repo>/` at the project root, whatever the working directory: the PDF `<owner>-<repo>.pdf` and one JPG per page, `page-01.jpg` onward, numbered with two digits, or three when the PDF has more than 99 pages, per D1. The names are the current names GitHub returns, after NFR-SEC-10. The folders are created when missing | Must | <code style="color: green">Done</code> |
| FR-OUT-02 | A second run for the same repository replaces the earlier PDF and page images, and leaves no page image numbered beyond the new page count | Must | <code style="color: green">Done</code> |
| FR-OUT-03 | Each JPG shows the PDF page of the same number at 150 dpi and quality 90, so an A4 page is 1240 by 1754 pixels, per D1 | Must | <code style="color: green">Done</code> |
| FR-OUT-04 | Every PDF page is A4 portrait within ISO 216's tolerance of 2 mm, and every JPG is exactly 1240 by 1754 pixels, per D5 | Must | <code style="color: green">Done</code> |
| FR-OUT-05 | The PDF opens in a standard viewer with no network connection: every image and font it shows is inside the file | Must | <code style="color: green">Done</code> |
| FR-OUT-06 | Every page shows the header `<owner>/<repo>`, and the footer `Page <x> of <y>` with `Source: github.com/<owner>/<repo>, <YYYY-MM-DD>` | Should | <code style="color: green">Done</code> |
| FR-OUT-07 | The PDF carries an outline with one entry per section heading, and is a tagged PDF | Should | <code style="color: green">Done</code> |

#### GitHub Token

| Code | Requirement | Priority | Status |
| :- | :- | :- | :- |
| FR-AUTH-01 | Every requirement above, except FR-PKG-01, holds for a public repository with no token configured | Must | <code style="color: green">Done</code> |
| FR-AUTH-02 | When `GITHUB_TOKEN` holds a token, read from the environment or from the gitignored `.env` at the project root, every request to `api.github.com` carries it, per D3 and NFR-SEC-12. The token is never read from a flag, from a `.env` in the working directory, or from any other file, and `.env.example` holds the variable's name with an empty value | Should | <code style="color: green">Done</code> |

### 3.2 Non-Functional Requirements

NFR-SEC-01 to NFR-SEC-17 are the security-engineer's design check of 2026-11-28, word for word, and replace the twelve drafted at intake. Two changes were made in wave 1's fix round on 2026-11-28: NFR-SEC-14 and NFR-SEC-16 no longer cite a standard outside this repository, and NFR-SEC-01's check names both forms of a query holding an address. In wave 2's fix round, NFR-SEC-15 and NFR-SEC-08's check were corrected to what Chromium writes, with each goal unchanged. At the wave 2 close, NFR-SEC-04's render limit and its check were aligned with the one join on the render worker thread, with the 120 s goal unchanged.

| Code | Category | Requirement | Priority | Status | How it is checked |
| :- | :- | :- | :- | :- | :- |
| NFR-SEC-01 | Security | **Input gate.** Before parsing, `--src` must be at most 300 characters of printable ASCII with no whitespace. The owner and repository names are matched in full with `re.fullmatch` and explicit ASCII character classes. Never `\w`, `\d`, `str.isalnum()`, or a `$` anchor, which also matches before a trailing newline. A path segment is never percent-decoded, so `%` fails the match. Any failure rejects the link under FR-URL-03 with no network request. Every URL the script requests is built from the validated names, and the link itself is never requested | Must | <code style="color: green">Done</code> | A table test where each input is rejected and the mock transport records no request: a trailing `\n`, `%0a`, `own%65r`, a Cyrillic `і` inside `github`, a fullwidth `ｇｉｔｈｕｂ.com`, U+202E, a zero-width space in the owner, user information, `:443`, `github.com.evil.example`, `/a/..`, and a 301-character link. A query holding `http://127.0.0.1/` is rejected when it takes the place of the path, and dropped with no request when it follows a valid path |
| NFR-SEC-02 | Security | **Two host lists, HTTPS only.** The API list is exactly `api.github.com`, and only URLs the code builds go there. The content list has exact names, no wildcard: `raw.githubusercontent.com`, `camo.githubusercontent.com`, `user-images.githubusercontent.com`, `private-user-images.githubusercontent.com`, `avatars.githubusercontent.com`, `objects.githubusercontent.com`, `release-assets.githubusercontent.com`, `media.githubusercontent.com`, `github.githubassets.com`, and `github.com`. A URL taken from repository content may go only to the content list, which does not hold `api.github.com`. The scheme is `https`, with the default port and no user information. An `http` URL is refused, not upgraded. The check compares the lower-cased host of the `httpx.URL` actually sent, by equality. TLS verification is never disabled, and a TLS failure never falls back. Any other image shows its alt text and link, per FR-MD-03 | Must | <code style="color: green">Done</code> | A recording transport across every QA fixture fails on any other scheme, host, or port. A README fixture with images at `http://169.254.169.254/latest/meta-data/`, `http://127.0.0.1/`, `http://[::1]/`, `https://example.com/x.png`, `//evil.example/x.png`, `https://raw.githubusercontent.com.evil.example/x.png`, `https://evilgithubusercontent.com/x.png`, and `https://api.github.com/user` shows alt text for each, and none is requested |
| NFR-SEC-03 | Security | **Redirects.** The HTTP client never follows a redirect itself (`follow_redirects=False`). The code follows at most 3 per request. Before each hop is sent, it must pass the host list the request started on, and the credential for that hop is decided again. A 4th redirect, or a hop that fails, ends that request: an image shows its alt text, and an API request stops the run under FR-FAIL-03. No address-resolution check is made, because the exact host list over verified TLS cannot reach a private address | Must | <code style="color: green">Done</code> | Fixtures where an allowed host redirects to `http://127.0.0.1/`, to `https://example.com/`, and through 4 hops inside the list, and where an API request redirects to `raw.githubusercontent.com`. Each redirect is refused |
| NFR-SEC-04 | Security | **Time limits.** Connect 5 s, idle read 15 s, and 20 s in total per request. The total is a deadline checked inside the streaming loop. All image downloads in one run stop after 60 s in total. Images not yet fetched show their alt text, and the run continues. Rendering, `set_content` and `pdf` together, stops at 120 s through one join on the render worker thread, and `set_content` carries no timeout of its own | Must | <code style="color: green">Done</code> | A server that accepts and never answers fails at 15 s. One that sends a byte every 10 s fails at 20 s. A README with 10 such images finishes its image step within 80 s. A code review finds the one 120 s join on the render worker thread, which covers both Chromium calls |
| NFR-SEC-05 | Security | **Size and count limits.** Every body is streamed and counted in decoded bytes, after `Content-Encoding`. It stops at its limit whatever `Content-Length` says. The limits are 5 MB for an API response, JSON or rendered HTML. They are 1 MB for a plain-text file from `raw.githubusercontent.com` and 5 MB for one image. A markup file listed at over 1 MB is not requested, and a release whose `body_html` is over 1 MB is not rendered, per FR-MD-07. At most 50 images, and 50 MB of images in total, are fetched per run. At most 30 requests go to `api.github.com` per run. An image over a limit falls under FR-MD-03. Any other limit stops the run with a one-line error and writes nothing, per FR-FAIL-07 | Must | <code style="color: green">Done</code> | Oversized fixtures for each limit. A 50 KB gzip response that inflates past 5 MB. A body with no `Content-Length` that never ends. A README with 60 images: 50 fetched, 10 shown as alt text. A request counter on the full fixture with a token stays at or under 30 |
| NFR-SEC-06 | Security | **One sanitizer for all GitHub HTML.** `clean_html` cleans the README, the community files, a markup license, and the release notes with `nh3`. Allowed tags: `a abbr b blockquote br code dd del details div dl dt em h1 h2 h3 h4 h5 h6 hr i img input ins kbd li mark ol p pre q s samp small span strong sub summary sup table tbody td tfoot th thead tr tt u ul var`. `clean_content_tags` holds `script` and `style`. Allowed attributes: `a` takes `href` and `title`. `img` takes `src`, `alt`, `title`, `width`, `height`, and `align`. `p`, `div`, `h1` to `h6`, `td`, and `th` take `align`. `td` and `th` also take `colspan` and `rowspan`. `ol` takes `start`, `input` takes `type`, `checked`, and `disabled`, and `details` takes `open`. Every allowed tag takes `dir`. No `style`, `id`, `name`, `on*`, `data-*`, or `srcset`. `set_tag_attribute_values` forces `input` to `type="checkbox"` with `disabled`, and forces `details` to `open`. `allowed_classes` permits only `markdown-alert` and its `-note`, `-tip`, `-important`, `-warning`, and `-caution` variants on `div`, and `markdown-alert-title` on `p`. The document's own CSS classes start with `doc-`, which content can never carry. One `attribute_filter` rewrites every URL. It keeps `a href` only as `http`, `https`, `mailto`, or a `#` fragment, after resolving it against the file's blob base. It turns `img src` into a data URI from the downloader in NFR-SEC-02 to NFR-SEC-05 and NFR-SEC-09, or removes it. It never raises. Comments are stripped | Must | <code style="color: green">Done</code> | A hostile fixture holds the SRS cases plus: `<svg><a xlink:href="javascript:alert(1)">`, `<math>`, `<a href="data:text/html,x">`, `<a href="JaVaScRiPt:x">`, `<a href="java&#x09;script:x">`, `<meta http-equiv="refresh" content="0;url=https://example.com">`, `<base href="https://example.com/">`, `<img srcset="https://example.com/a.png 2x">`, `<div class="doc-cover">`, `<input type="text" value="x">`, and a closed `details`. The final HTML holds no `<script`, `on…=`, `javascript:`, `vbscript:`, `data:` outside `img src`, `<iframe`, `<object`, `<embed`, `<form`, `<svg`, `<math`, `<meta`, `<base`, a content `style`, or a `doc-` class. The PDF holds no `/JavaScript`, `/JS`, `/Launch`, or `/EmbeddedFile` |
| NFR-SEC-07 | Security | **Escaping in our own template.** Values the code places in the document outside `clean_html` are escaped with `html.escape(value, quote=True)`. These are the description, topics, homepage, license name and terms, fork parent, release names, tags, asset names, package names, the `<title>`, and the owner and repository names in the Playwright header and footer templates. GitHub links in an `href` are built from validated names. The homepage and a package `html_url` become links only when their scheme is `http` or `https`; otherwise they are shown as text only. The CSS is a constant in source, and no GitHub value reaches it | Must | <code style="color: green">Done</code> | A fixture repository puts `<img src=x onerror=alert(1)><style>body{display:none}</style>` in its description, a release name, a tag, an asset name, and a package name, and sets the homepage to `javascript:alert(1)`. Each appears as literal text, and the homepage is not a link |
| NFR-SEC-08 | Security | **Chromium lockdown.** Chromium launches with `chromium_sandbox=True`, because Playwright's default is `False`. It runs Playwright's own Chromium, with no `channel` and no `executable_path`. It takes no argument that weakens it, such as `--no-sandbox`, `--disable-web-security`, or `--allow-file-access-from-files`. If the sandbox cannot start, the run stops with a one-line error and never retries without the sandbox. The context sets `java_script_enabled=False`, `offline=True`, and `user_agent` set to the project name and version. `page.route("**/*")` aborts every request and is installed before any content. The HTML is loaded only with `page.set_content()`, never from a `file://` URL or a temporary HTML file. The first element of `<head>` is the CSP meta tag `default-src 'none'; img-src data:; style-src 'sha256-<hash of the one style element>'; base-uri 'none'; form-action 'none'`. The policy holds no `unsafe-inline`, and the template uses no `style` attribute. The browser is closed on every exit path | Must | <code style="color: green">Done</code> | Rendering the hostile fixture records no `request` event for an `http`, `https`, or `file` URL. `render()` receives raw HTML holding `<img src="file:///…">`, pointing at a real local PNG, and `<img src="https://example.com/x.png">`; the PDF contains neither image, though Chromium may draw its own broken-image icon in their place. A code review finds `chromium_sandbox=True`, no `goto(`, and no weakening argument |
| NFR-SEC-09 | Security | **Images.** The type comes from the bytes, never from the extension or `Content-Type`. Raster images are opened only with `PIL.Image.open(fp, formats=["PNG", "JPEG", "GIF", "WEBP"])`. An SVG is accepted when its first 1 KB, decoded as UTF-8, contains an `<svg` start tag. Anything else shows its alt text. The data URI's MIME type follows the detected type. Raster dimensions are read from the header before decoding, with at most 25 MP per image and 100 MP per document; an image over either limit shows its alt text. `Image.MAX_IMAGE_PIXELS` is never raised or set to `None`. Python never parses an SVG, and an SVG reaches Chromium only as an `img` data URI. Every image is drawn within one printable page | Must | <code style="color: green">Done</code> | Fixtures: HTML served as `image/png`, a PNG named `.svg`, an EPS file, and a 20,000 by 20,000 PNG compressed under 1 MB. Also a 1 by 100,000 image, and an SVG holding `<script>`, `<image href="file:///C:/Windows/win.ini">`, and `<image href="https://example.com/x.png">`. Nothing executes, no local content appears, no request is made, and the tall image fits on one page |
| NFR-SEC-10 | Security | **Data from GitHub is checked before use.** A full name GitHub returns must pass the NFR-SEC-01 patterns before it is used in a URL, a path, the terminal, or the document; otherwise the run stops. That covers a renamed repository, a fork parent, and `<owner>/.github`. A file from a directory listing is used only when its whole name, case-insensitively, is README, CONTRIBUTING, CODE_OF_CONDUCT, CODE-OF-CONDUCT, SECURITY, LICENSE, LICENCE, or COPYING. That name may carry no extension, or one extension of 1 to 8 ASCII letters. Every value placed in a URL path is percent-encoded segment by segment with `urllib.parse.quote(segment, safe="")`, including file paths, the default branch, and tags. The host of every built URL is a literal in the code. A field with the wrong type stops the run | Must | <code style="color: green">Done</code> | A listing with `README.md?ref=x` and `README.md#x` uses neither name. A default branch `main#x` is requested as `main%23x`. A renamed repository whose `full_name` is `evil/../../x`, or holds `\x1b[2J`, stops the run with nothing written |
| NFR-SEC-11 | Security | **Public data only, with or without a token.** A repository is read only when its metadata has `private` set to `false` and `visibility` set to `public`. The check runs on the final response after any redirect, and on `<owner>/.github` before any file is inherited; a `.github` that is not public is treated as absent. A private or internal repository gets the same message as a missing one, per FR-FAIL-01. A release with `draft: true` is dropped before anything reads it. A package is listed only when its `visibility` is `public` and its `repository.full_name` matches the repository, ignoring case. The request also sends `visibility=public` | Must | <code style="color: green">Done</code> | Mocked, with a fake token: a private repository, an internal one, and one with no `visibility` field each exit 1. A private `<owner>/.github` holding CONTRIBUTING is not inherited. A draft release is not listed. Neither a private package nor a public package of another repository is listed |
| NFR-SEC-12 | Security | **The token.** It is read once into the settings object from `GITHUB_TOKEN`. An empty value means no token. If a `.env` is read, it is the project root's `.env` and never one in the working directory, and it is gitignored. A value that is not 1 to 255 characters from `A-Z`, `a-z`, `0-9`, and `_` stops the run before any request with `error: GITHUB_TOKEN is not a valid token`, without echoing it. The token is sent as `Authorization: Bearer` to `api.github.com` only, decided again for every hop. Content requests carry no credential of any kind: no netrc (`httpx.NetRCAuth` is never used) and no cookie set by another host. The token never reaches the terminal, a log, the document, or an error. FR-FAIL-03's `<reason>` comes from a fixed set, and FR-FAIL-05 prints only the exception class name, never `str(exc)` or `repr(exc)`, and no traceback. A 401 stops the run and never falls back to anonymous access. When a token is used, stderr prints one line: `Using GITHUB_TOKEN from the environment.` | Must | <code style="color: green">Done</code> | With a fake `ghp_` token: the captured stdout and stderr and the PDF text hold no copy of it. Request headers recorded per host show `Authorization` only on `api.github.com`. A token holding `\r\nX-Evil: 1` is rejected before any request. A 401 exits 1 with no second, anonymous request |
| NFR-SEC-13 | Security | **Terminal output.** stdout and stderr carry only fixed messages, the validated owner and repository names, counts, and local paths. No text from GitHub is printed, including an API `message`, a description, or a file name | Must | <code style="color: green">Done</code> | A mocked GitHub error whose `message` is `\x1b[2J\x1b]0;x\x07`, and a description holding ANSI codes. The captured output holds no `\x1b` and no `\x07` |
| NFR-SEC-14 | Security | **Output path.** The output folder is `ROOT / "output"`, with `ROOT` declared once. The document folder is `<owner>-<repo>`, built from names that passed NFR-SEC-01 and NFR-SEC-10. The folder and every file are resolved and confirmed inside `ROOT / "output"` with `Path.resolve()` and `is_relative_to`. A symlink or junction that resolves elsewhere stops the run. The run writes into a temporary folder it creates inside `output/` and replaces the old files only after success, per FR-FAIL-07. Cleanup deletes only `<owner>-<repo>.pdf` and files named `page-NN.jpg` or `page-NNN.jpg` in that folder. It never calls `shutil.rmtree` on a computed path; the only exception is the temporary folder the run created. Temporary files and Chromium's profile are removed on every exit path | Must | <code style="color: green">Done</code> | The project and temporary folders are listed before and after a successful run and a failed run. With `output/<owner>-<repo>` pre-created as a junction or symlink to an outside folder, the run stops and the target is unchanged. A stray `notes.txt` in the document folder survives a second run |
| NFR-SEC-15 | Security | **Document metadata and size.** The PDF's Info dictionary and XMP hold no local path, user name, host name, OS identifier, token, or operator identity. The Title is `<owner>/<repo>`. The Creator Chromium writes is `Chromium`, which names no OS. JPGs are saved without EXIF. A PDF over 300 pages stops the run before any JPG is written, with `error: the document has <n> pages, over the limit of 300`. Nothing is written, per FR-FAIL-07 | Must | <code style="color: green">Done</code> | `pypdfium2`'s `get_metadata_dict()` on the reference document holds no `Windows NT`, `Linux`, or `X11`, and no local user name or path. A fixture that renders more than 300 pages exits 1, writes nothing, and leaves an earlier document byte-identical |
| NFR-SEC-16 | Security | **Dependencies.** Every direct dependency is pinned to a bounded major range, and one lockfile, a `pip freeze` output, is committed. At every release: `pip-audit` runs locally against the lockfile, and a high or critical finding in a direct dependency blocks the release. `playwright` is upgraded to its latest release in range and `playwright install chromium` is run again, because `pip-audit` does not check the bundled Chromium. The release audit records the Chromium version. Nothing runs in CI | Must | <code style="color: yellow">Partial</code> | A review of `pyproject.toml` and the lockfile. The release audit report shows the `pip-audit` output and the Chromium version |
| NFR-SEC-17 | Security | **What the documents say.** `README.md` and `SECURITY.md` state four things. First, the token is optional: a classic token with only `read:packages` and an expiry date, never one with `repo`. Second, a `GITHUB_TOKEN` that another tool already set is used if present. Third, Linux needs Chromium's sandbox, and the run stops without it. Fourth, `pip-audit` runs locally at each release, not in CI | Must | <code style="color: yellow">Planned</code> | A review of F-006 and F-007 |
| NFR-PERF-01 | Performance | For a repository whose README is under 50 KB with under 30 images, a run finishes in under 30 s on a 20 Mbit/s connection | Should | <code style="color: green">Done</code> | QA times three runs on its reference repository |
| NFR-PERF-02 | Performance | A run sends at most 20 requests to `api.github.com` without a token, so GitHub's unauthenticated limit of 60 an hour allows three runs an hour, and at most 30 with a token, per NFR-SEC-05 | Must | <code style="color: green">Done</code> | A test counts the requests of a run on the fixture with every file, release, and package present, once without a token and once with a fake one |
| NFR-PORT-01 | Portability | The same command writes a document with the same sections and content on Windows 11, in PowerShell and in Git Bash, and on Linux, with Python 3.13 | Must | <code style="color: yellow">Partial</code> | QA runs the reference repository on Windows, and in a `python:3.13-slim` container run as a non-root user with the seccomp profile from Playwright's Docker guide, so Chromium's sandbox starts, per NFR-SEC-08 <code style="color: yellow">Needs Verification</code> |
| NFR-PORT-02 | Portability | Setup needs Python 3.13, the README's commands, and Playwright's Chromium, downloaded once with `playwright install chromium`, per D2. On Linux, the system libraries Chromium needs and the font packages of NFR-PORT-03 are installed by the README's commands | Should | <code style="color: yellow">Partial</code> | QA follows the README in a clean Windows environment and a clean `python:3.13-slim` container |
| NFR-PORT-03 | Portability | Text in any script never fails a run. Glyphs come from the system's fonts, and no font is bundled, per D16. Chinese, Japanese, Korean, Thai, Arabic, and emoji render with real glyphs on Windows 11, and on Linux once the font packages the README names, `fonts-noto-cjk` and `fonts-noto-color-emoji`, are installed. A character no installed font holds renders as a visible placeholder | Must | <code style="color: yellow">Planned</code> | A fixture README holding Latin, Chinese, Arabic, and emoji text, rendered on Windows and in the container with the README's font packages |
| NFR-SHARE-01 | Sharing | The PDF has at most 300 pages, per NFR-SEC-15. A PDF over 100 MB prints one line on standard error, `warning: the PDF is over 100 MB, the most LinkedIn accepts in a document post`, and the run still succeeds | Must | <code style="color: yellow">Partial</code> | QA measures the documents of its reference repositories, and a code review finds the warning. The CTO uploads one to LinkedIn, per CTO Action 6 in PLAN <code style="color: yellow">Needs Verification</code> |
| NFR-READ-01 | Readability | Body text is at least 11 pt on an A4 page | Should | <code style="color: green">Done</code> | QA reads the font sizes from the reference document |
| NFR-DOC-01 | Documentation | A stranger goes from a clone to a document using only the README's commands, on Windows and on Linux | Must | <code style="color: yellow">Planned</code> | QA follows the README in a clean environment, under NFR-PORT-02 |
| NFR-DOC-02 | Documentation | The repository root carries `LICENSE`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, and `CONTRIBUTING.md` | Must | <code style="color: yellow">Partial</code> | A listing of the repository root at the release |
| NFR-DOC-03 | Documentation | `SECURITY.md` names the supported version and a private channel for reporting a vulnerability | Must | <code style="color: yellow">Planned</code> | A review of `SECURITY.md` |
| NFR-DOC-04 | Documentation | `CLAUDE.md` and `AGENTS.md` are byte-identical | Must | <code style="color: green">Done</code> | A file comparison |
| NFR-MAINT-01 | Maintainability | Every `.py` file passes `ruff format --check` and `ruff check` | Must | <code style="color: yellow">Partial</code> | QA runs both at every wave |
| NFR-REL-01 | Release | `pyproject.toml` holds the version, `0.1.0` for the first release, and no other file holds a version literal | Must | <code style="color: yellow">Partial</code> | A code review |

### 3.3 External Interfaces

#### 3.3.1 User Interface

The script has two surfaces: the terminal, and the document it writes. Placeholders are in brackets.

A successful run with no token, where the note goes to standard error:

```text
> python main.py --src="https://github.com/[owner]/[repo]?tab=readme-ov-file"
Reading [owner]/[repo] from GitHub
note: packages were not checked, GitHub lists them only for a classic token with read:packages
Document written to output/[owner]-[repo]/[owner]-[repo].pdf, with [n] page images
```

A rejected link:

```text
> python main.py --src="https://gitlab.com/[owner]/[repo]"
usage: main.py [-h] --src SRC
error: --src must be a GitHub repository link, such as https://github.com/<owner>/<repo>
```

A repository that cannot be read:

```text
> python main.py --src="https://github.com/[owner]/[repo]"
Reading [owner]/[repo] from GitHub
error: repository [owner]/[repo] was not found or is not public
```

The document, page by page, in the order of FR-COMM-01:

```text
Page 1, the cover
  [owner]/[repo]
  [description], or: No description provided.
  [topic]  [topic]  [topic]
  [language] | [license name] | Latest release [tag], [date] | Updated [date] | [n] stars | [n] forks
  Archived | Fork of [owner]/[repo]            (only when it applies)
  https://github.com/[owner]/[repo]
  [homepage]
  Generated [date]

Page 2, At a glance
  README             Included | Not provided
  Releases           Included | None published
  Packages           Included | None published | Not checked
  Contributing       Included | Inherited from [owner]/.github | Not provided
  Code of Conduct    Included | Inherited from [owner]/.github | Not provided
  Security policy    Included | Inherited from [owner]/.github | Not provided
  License            Included | Not provided
  License summary, from GitHub
    Permissions      [permission], [permission]
    Conditions       [condition]
    Limitations      [limitation], [limitation]

Then each section on a new page, left out when its content is absent
  About              [README rendered: headings, lists, tables, code, images]
  Releases           [name]  [tag]  [date]  [Pre-release]
                     [release notes rendered]
                     [asset file name]  [size]
                     [n] more releases: https://github.com/[owner]/[repo]/releases
  Packages           [name]  [type]  [n] versions  [link]
  Contributing       Inherited from [owner]/.github   (only when it is)
                     [CONTRIBUTING rendered]
  Code of Conduct    [CODE_OF_CONDUCT rendered]
  Security Policy    [SECURITY rendered]
  License            [license name] ([SPDX identifier])  [link to the license file]
                     [full text]

On every page
  Header             [owner]/[repo]
  Footer             Page [x] of [y]    Source: github.com/[owner]/[repo], [date]
```

#### 3.3.2 Hardware and Software Interface

| Component | Interface |
| :- | :- |
| Runtime | Python 3.13 in a `.venv`, on Windows 11 and on Linux |
| Renderer | Playwright's own Chromium, downloaded once with `playwright install chromium`, run sandboxed, offline, and with JavaScript off, per NFR-SEC-08 |
| Fonts | The operating system's fonts, nothing bundled. On Linux, the font packages the README names, per NFR-PORT-03 |
| Network | HTTPS to the API list and the content list of NFR-SEC-02 only |
| Storage | The output folder, a temporary folder the run creates inside it, and Chromium's temporary profile, both removed on every exit, per NFR-SEC-14 |
| Configuration | The optional `GITHUB_TOKEN`, from the environment or the project root's gitignored `.env`, per FR-AUTH-02 |
| GitHub REST API | `https://api.github.com` |
| GitHub content hosts | The content list of NFR-SEC-02, such as `https://raw.githubusercontent.com` and `https://camo.githubusercontent.com` |
| Viewer | Any standard PDF viewer, and any image viewer for the JPGs |

#### 3.3.3 Communication Interface

| Pair | Protocol | Format | Authentication |
| :- | :- | :- | :- |
| Owner and the script | Command line | One flag in. Lines of text, an exit code, and the document out | None |
| The script and GitHub's REST API | HTTPS `GET` | JSON, and GitHub's rendered HTML | None, or `Authorization: Bearer` with the owner's token, per FR-AUTH-02 and NFR-SEC-12 |
| The script and a GitHub content host | HTTPS `GET` | File and image bytes | None of any kind, per NFR-SEC-12 |
| The script and Chromium | A local process driven by Playwright, never the network | One HTML page in, one PDF out | None |
| Owner and LinkedIn | Manual upload, outside the system | The PDF | The owner's own account |

### 3.4 Acceptance Criteria

QA's reference set, named in its first report of wave 2, holds one public repository with every file, at least one release, and at least one package, and one public repository with none of them. Offline checks run against fixtures with GitHub mocked at the transport.

- [ ] FR-CLI-01 and FR-CLI-04: a run on the full reference repository prints both lines and exits with code 0, and the PDF and its page images exist at the printed path.
- [ ] FR-CLI-02 and FR-CLI-03: an extra option, a positional argument, a missing `--src`, and an empty `--src` each exit with code 2 and make no request.
- [ ] FR-URL-01 and FR-URL-02: each accepted form, including no scheme, `.git`, `/tree/main`, `?tab=readme-ov-file`, `www.`, and upper-case host, resolves to the same owner and repository.
- [ ] FR-URL-03: each rejected form in the requirement exits with code 2 and makes no request.
- [ ] FR-FAIL-01 to FR-FAIL-05 and FR-FAIL-08 to FR-FAIL-14: a missing repository, a private and an internal one read with a fake token, a rate limit with and without a token, a timeout, a rejected token, a missing Chromium, an empty repository, an API body over its limit, a sandbox that cannot start, a render past its timeout, an output folder that is a junction, and an injected unexpected error each print their one line, no traceback, and the right exit code.
- [ ] FR-FAIL-06 and FR-FAIL-07: a timeout while reading the CONTRIBUTING file stops the run, writes no document, and leaves an earlier document byte-identical.
- [ ] FR-ID-01 to FR-ID-04: the cover shows the fixture's name, description, topics, facts, labels, link, homepage, and the run's UTC date, `No description provided.` for an empty description, and a `javascript:` homepage as text that is not a link.
- [ ] FR-GLANCE-01 and FR-GLANCE-02: the full reference repository shows `Included` for every kind and GitHub's license summary; the empty one shows `Not provided` and `None published`; a run with no token shows `Not checked` for Packages.
- [ ] FR-README-01 to FR-README-03, FR-COMM-01, FR-COMM-03, and FR-LIC-01 to FR-LIC-04: the full reference repository shows every section in order, each on a new page, with the license's full text last; the empty one leaves every absent section out, with no blank page.
- [ ] FR-COMM-02: a fixture with the same file in `.github/` and the root shows the `.github/` copy; a fixture with no CONTRIBUTING whose owner's public `.github` has one shows it labelled `Inherited from <owner>/.github`; a LICENSE in `<owner>/.github` is never used.
- [ ] FR-REL-01 to FR-REL-05: a fixture with 8 published releases and 1 draft shows the newest 5 with their dates, labels, and assets, and the line counting 3 more.
- [ ] FR-PKG-01 to FR-PKG-04: with a fake token, a fixture listing packages and one listing none each show their own status; with no token, and with a 403 on the packages request, the run shows `Not checked`, prints its note, and exits with code 0.
- [ ] FR-MD-01 to FR-MD-08: a fixture README with every GFM element, relative links and images, an image from a host outside the content list, a code line of 300 characters, a table of 12 columns, a 2 MB file, and a Mermaid block renders with nothing cut off and each replacement text in place.
- [ ] FR-OUT-01 to FR-OUT-07: two runs, the second producing fewer pages, leave one PDF and only its own page images; each JPG is 1240 by 1754 pixels; the PDF opens with the network off; every page carries its header and footer; the outline lists each section.
- [ ] FR-AUTH-01 and FR-AUTH-02: the full reference repository's document with no token has every section except a checked package list; with a fake token, `Authorization` appears on requests to `api.github.com` only.
- [ ] NFR-SEC-01 to NFR-SEC-15: every check in the table above passes.
- [ ] NFR-SEC-16, NFR-SEC-17, NFR-PORT-01 to NFR-PORT-03, NFR-DOC-01 to NFR-DOC-04, NFR-MAINT-01, and NFR-REL-01: checked at the release regression.
- [ ] NFR-PERF-01, NFR-PERF-02, NFR-READ-01, and NFR-SHARE-01: measured on the reference documents and recorded in QA's report. LinkedIn's display is confirmed by the CTO.
