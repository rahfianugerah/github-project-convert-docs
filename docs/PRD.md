# PRD: GitHub Project Convert Docs

![Status](https://img.shields.io/badge/Status-WIP-D29922)

GitHub Project Convert Docs turns the link of a public GitHub repository into one document anyone can read without opening GitHub: its README, contributing guide, code of conduct, license, security policy, releases, and packages. It exists because a shared project today is only a link, and **a link shows a reader nothing until they click it and find their own way around GitHub**.

| Field | Value |
| :- | :- |
| Owner | rahfianugerah |
| Date | 28 November 2026 |
| Status | <code style="color: green">Approved</code> by the CTO on 2026-11-28 |
| Goal | An owner who shares a public GitHub repository turns its link into one document that anyone, developer or not, reads at a glance and that posts anywhere, LinkedIn included, with one command and one flag |

## Table of Contents

1. [Problem](#problem)
2. [Users](#users)
3. [What Is Built](#what-is-built)
4. [What Is Not Built](#what-is-not-built)
5. [Success Measure](#success-measure)
6. [Constraints](#constraints)
7. [Data](#data)
8. [Open Questions](#open-questions)

## Problem

When an owner shares a project today, on LinkedIn, in a chat, or in an email, the share is a link. A reader sees the repository's name and a one-line description in a preview card, and nothing more until they click it.

- **A link cannot be read where it was posted.** LinkedIn shows a document or an image inside the feed, where a reader pages through it without leaving. A repository link only opens GitHub in another page, and most readers scrolling a feed do not follow it.
- **A reader who does click has to find their way around GitHub.** The README is on the first page, but the contributing guide, the code of conduct, the license, the security policy, the releases, and the packages each sit behind a different file, tab, or sidebar link. A reader who is not a developer rarely finds them, so the parts that say how mature and how open a project is go unread.
- **Making that document by hand is slow, and it goes stale.** The owner copies the README into a word processor, takes screenshots, and exports a file. The result is out of date at the next release, so in practice nobody does it and the share stays a bare link.

The owner's own question states the problem: when a reader wants to see the project as a picture straight away, why can they not?

## Users

| Group | Who | How they use it |
| :- | :- | :- |
| Owners who share | A developer with a public GitHub repository who wants to show it on LinkedIn or anywhere else. Comfortable running one command in a terminal, with Python 3.13 on Windows or Linux | Copy the repository link from the browser, run one command, then upload or send the file it writes |
| Public readers | Recruiters, peers, clients, and anyone in the owner's network, developers or not, often on a phone and often without a GitHub account | Read the whole project where it was posted, without opening GitHub |

The first daily user is the CTO, rahfianugerah, sharing the CTO's own repositories. Whether other owners will use it, and how many, is To be confirmed <code style="color: yellow">Needs Confirmation</code>.

## What Is Built

| No | Capability | What a user can do |
| :-: | :- | :- |
| 1 | One command, one flag | Run `python main.py --src="https://github.com/<owner>/<repo>"` with a link copied from the browser, and get the document. A link that is not a GitHub repository is refused with a message saying what to paste instead |
| 2 | Project identity | See on the first page which repository the document describes: its name, owner, description, topics, key facts, link, and the date the document was made. See on the second page, at a glance, which of the seven kinds of content below the project includes |
| 3 | README | Read the project's README as formatted text, with its headings, lists, tables, code, links, and images |
| 4 | Community files | Read the project's contributing guide, code of conduct, and security policy, each in its own section. Where the project has none, read the default its owner publishes in a public `.github` repository, labelled as inherited, as GitHub itself shows it. Where neither exists, the second page says so |
| 5 | License | See which license the project uses, what it permits, requires, and limits in GitHub's own summary, and its full text, or that it has none |
| 6 | Releases | See the project's 5 most recent releases, with their dates, release notes, and files |
| 7 | Packages | See the packages the project publishes on GitHub Packages, or that none are published, or that they were not checked because GitHub lists them only to a request carrying a token |
| 8 | A document that shares anywhere | Get one A4 PDF that opens without GitHub or a network connection and uploads to LinkedIn as a document post, and one JPG per page that sends as a photo on any other platform |
| 9 | Safe on any repository | Run it on a repository whose content is hostile, and be certain that content cannot run code, reach the owner's own network, or write anywhere except the output folder |

## What Is Not Built

| Left out | Why |
| :- | :- |
| Private repositories | They need the owner's credentials, and their content is not meant to be shared in public |
| GitLab, Bitbucket, other hosts, and gists | The request is for GitHub repository links only |
| A summary or rewrite by a language model | The document shows the project's own words. No model means no API key, no cost per run, and nothing invented |
| Translation | The content stays in the repository's own language, and the document's own labels are English |
| A web page, a frontend, a hosted service, or an API | The product is a script the owner runs on their own machine |
| A CI workflow, GitHub Actions, or any paid service | The owner's standing rule for every project |
| Posting to LinkedIn or anywhere else | The owner uploads the file. The script never holds a social account or posts on anyone's behalf |
| Other repository content: source code, issues, pull requests, wiki, discussions, contributors, star history, and declared dependencies | Not asked for. Each is another data source and another section to maintain |
| More flags, an option file, or settings for format, page size, theme, or output folder | The owner asked for exactly one flag, so the command stays one line. Every such choice is fixed once in the requirements |
| Several repositories in one run | One link, one document |
| Regenerating the document on every release | The owner runs the command again when they want a fresh copy |
| Editing the document | The output is generated, not an editor. A change is made in the repository, then the document is generated again |
| Drawing Mermaid diagrams, math, GeoJSON, or STL | GitHub draws these with JavaScript in the browser, and the document runs none, so each shows as its source |
| Choosing a branch or a tag | The document shows the default branch at the moment of the run, as the repository's main page does |

## Success Measure

- A first-time owner goes from cloning this repository to a document for a public repository using only the README's setup commands and one `python main.py --src="..."` command, on Windows and on Linux.
- The CTO uploads one generated file to LinkedIn and it displays inside the post, every page readable on a phone.
- For QA's reference repositories, each of the seven content kinds, the README, the contributing guide, the code of conduct, the license, the security policy, the releases, and the packages, is either in the document or named on its second page as `Not provided`, `None published`, or `Not checked`. None is ever silently absent.
- A hostile test repository produces a document with no script in it, no request to a private network address, and no file written outside the output folder.

## Constraints

- **GitHub is the only data source, and its API has a budget.** Without a token, GitHub's REST API answers 60 requests per hour from one IP address, so one run has to stay well inside that.
- **Reading packages needs a token.** GitHub's packages API answers only a request carrying a classic personal access token with `read:packages`, which the system-analyst confirmed against the live API on 2026-11-28. Without one, the packages are not checked and the document says so.
- **One flag, `--src`, is the CTO's decision.** No other choice is offered on the command line.
- **The script runs locally with Python 3.13, on Windows and on Linux.** It has no frontend.
- **Public repositories only.** The document is meant to be shared, so it holds only what anyone can already see on GitHub.
- **The PDF has to fit what LinkedIn accepts.** For a document post that is 300 pages and 100 MB, per third-party sources, since LinkedIn's own page was not checked. The CTO confirms it with one upload <code style="color: yellow">Needs Verification</code>.

## Data

- **Read:** public data of the one repository the link names: its name, owner, description, topics, and default branch; its README, contributing guide, code of conduct, license, and security policy; GitHub's summary of its license; its releases, with their names, tags, dates, notes, and files; its packages, with their names, types, and links; the community files its owner's public `.github` repository provides where the repository has none; and the images those files show.
- **Written:** one PDF and one JPG per page per run, in `output/<owner>-<repo>/` at the project root, which is gitignored. Temporary files are removed when the run ends. Nothing else is written, and nothing is sent anywhere except the requests that read GitHub and the images.
- **Personal data:** the files and release notes can carry names, handles, and contact addresses the repository owner published, such as a code of conduct's enforcement contact. The document reproduces them exactly as published, for the owner to share. The script stores nothing else about them and logs nothing.
- **Token:** an optional GitHub token, read from `GITHUB_TOKEN` in the owner's environment or in the project root's gitignored `.env`. It is never committed, never printed, and never in the document.

## Open Questions

The CTO decided all sixteen on 2026-11-28, each recorded as D1 to D16 in [PLAN.md](PLAN.md). One question stays open, under Users: how many owners besides the CTO will use the script.

| No | Question | Who decides | Decided on 2026-11-28 |
| :-: | :- | :- | :- |
| 1 | The output format: a PDF, a set of page images, or both | The CTO, on the system-analyst's recommendation | A PDF plus one JPG per page, at 150 dpi and quality 90, in `output/<owner>-<repo>/` |
| 2 | Whether setup may need anything beyond Python 3.13 and the project's own install, such as a system library or a downloaded browser, which the choice of rendering engine decides | The CTO, on the system-analyst's recommendation | Yes: Playwright's Chromium, downloaded once with `playwright install chromium` |
| 3 | GitHub token: none at all, or an optional token read from the owner's environment, never from a flag | The CTO, on the system-analyst's recommendation | An optional `GITHUB_TOKEN` environment variable, never a flag, also read from the project root's gitignored `.env` |
| 4 | What the Packages section does when GitHub will not list the packages without a token | The CTO, on the system-analyst's recommendation | The second page says `Not checked`, the section is left out, and the terminal prints one line. Checked and empty says `None published` |
| 5 | The page size and orientation: A4 portrait, or a page shaped for a LinkedIn document post | The CTO, on the system-analyst's recommendation | A4 portrait |
| 6 | Which hosts the README's images may come from: GitHub's own hosts only, or any public HTTPS host, which most README badges need | The CTO, on the security-engineer's and the system-analyst's recommendation | GitHub's own content hosts only. GitHub already proxies every other README image through its own image proxy |
| 7 | The numbers the SRS proposes: request timeouts and redirects, the largest file and image read, the most images per document, the requests and run time of one run, the smallest body text, and LinkedIn's limits for a document post | The CTO, on the security-engineer's proposal at the design check for the security limits, and on the system-analyst's for the rest | The limits the security-engineer settled at the design check, and the system-analyst's 30 s run and 11 pt body text |
| 8 | Whether the License section shows only the license name, or its full text as well | rahfianugerah | GitHub's summary of the license on the second page, and the full text in the last section |
| 9 | How many releases the document shows. Proposed: the 5 most recent | rahfianugerah | The 5 most recent |
| 10 | Whether a contributing guide, code of conduct, or security policy inherited from the owner's `.github` repository counts as present. Proposed: only the repository's own files count | rahfianugerah | Yes: a file the repository lacks is taken from the owner's public `.github` repository and labelled `Inherited from <owner>/.github`. A license is never inherited |
| 11 | Whether "packages" means the GitHub Packages shown on the repository page, as this PRD assumes, rather than the dependencies the code declares | rahfianugerah | GitHub Packages |
| 12 | Whether the request's mention of "as in the PDF" refers to a reference PDF whose look the document should follow | rahfianugerah | No reference PDF exists. The layout is the system-analyst's |
| 13 | The license of this project itself: MIT or Proprietary | rahfianugerah | MIT, the default matching the owner's public projects. The CTO can change it before any push |
| 14 | The contact address for Code of Conduct enforcement in this project | rahfianugerah | The maintainer, rahfianugerah, through the contact on the maintainer's GitHub profile, with no email address in the file |
| 15 | Whether this repository will be published on GitHub, and its remote URL | rahfianugerah | Assumed `https://github.com/rahfianugerah/github-project-convert-docs`, created and pushed only on the CTO's word |
| 16 | Whether text in scripts beyond Latin, such as Chinese, Japanese, Korean, or Arabic, has to render with real glyphs, at the cost of a much larger font bundle | The CTO, on the system-analyst's recommendation | System fonts, nothing bundled. Windows 11 has the glyphs, and the README names the Linux font packages |
