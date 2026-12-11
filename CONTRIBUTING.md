# Contributing

Bug reports, ideas and pull requests are welcome. This is a personal project,
maintained on a best-effort basis.

## No personal data

This repository is public. Never put a real CV, work history, salary figure,
recruiter message or confidential employer detail in a commit, an issue or a
pull request. Examples use made-up people and companies.

Found a security problem, or real personal data in the repository? Report it
privately, as described in [SECURITY.md](SECURITY.md).

## Make a change

1. Fork the repository and create a branch from `main`.
2. Make the change. The layout and the rules are in [AGENTS.md](AGENTS.md); they
   apply to people and to agents.
3. Run the checks in
   [AGENTS.md, "Check before you commit"](AGENTS.md#check-before-you-commit).
   You need Python 3.10 or newer and nothing else. The PDF export tests are
   skipped without the PDF tools; CI runs them. Optionally, `pre-commit install`
   runs the file and secret checks on each commit.
4. Open a pull request.

Leave `version` as it is: the maintainer changes it when making a release.

## Review and release

- CI must pass: the tests on Python 3.10 and 3.14, plugin validation, PDF
  export, a secret scan and a vulnerability scan. On your first contribution,
  the maintainer approves the CI run before it starts.
- Pull requests are squash merged, so the title becomes the commit message.
- A merge to `main` that raises the version is released automatically: tag and
  GitHub Release, with notes from [CHANGELOG.md](CHANGELOG.md).
