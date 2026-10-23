# Authentic collaboration

Confirm your own GitHub account and set your own Git name/email. Never use the other person's credentials or author identity. No commits are created by this automation.

```sh
git config --local user.name "Your confirmed name"
git config --local user.email "Your own GitHub noreply address"
git switch -c docs/alperen-internship-journal
# Edit only evidence you can attest; run the checks in README.
git add <reviewed-paths>
git commit -m "docs: add evidence-backed weekly retrospective"
git push -u origin HEAD
```

Mustafa should use `docs/mustafa-internship-journal`. Other planned branches: `feat/alperen-technical-reports`, `feat/mustafa-technical-reports`, `feat/joint-engineering-reports`, `feat/benchmark-dashboard`, `docs/final-internship-report`. Base feature branches on `main` after maintainers confirm the default branch. Local branch references are prepared at the audited HEAD without synthetic commits; begin your own work on the appropriate branch. No branches have been pushed.

Open a PR using the template. The other contributor reviews evidence, ownership, disclosure and reproducibility. Use `docs:`, `feat:`, `fix:`, `test:` or `ci:` prefixes. Preserve meaningful authentic commits and timestamps. Coauthor trailers require actual joint authorship and consent.

Once Mustafa confirms his account, add his exact handle to CODEOWNERS for `/contributors/mustafa/`; use both confirmed accounts for joint documentation. Alperen's handle currently comes from local configuration and also requires account confirmation. CODEOWNERS is intentionally inactive pending that check.

Repository administrator setup (requires GitHub privileges): set `main` as default, require PRs, one independent approval, dismiss stale reviews, require Quality checks, restrict force pushes/deletion, enable secret scanning where supported, and create a protected `github-pages` environment with a rights/disclosure reviewer. Do not mark these settings as enabled until inspected on GitHub.

Commit share, activity ownership and joint outcomes are separate metrics. Missing PR exports stay unknown. New journals must reference evidence IDs and distinguish event date from writing date. Authors should review or replace draft reflections in their own words.
