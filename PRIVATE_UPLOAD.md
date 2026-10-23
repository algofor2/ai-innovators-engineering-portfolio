# Private portfolio upload

This is a clean export of the independently authored SmartScale technical portfolio. The original working repository and its Git history remain unchanged. This repository starts with its own present-day commit; it does not simulate historical internship commits.

Operational databases, WAL/SHM files, logs, real environment files, private keys, contact-page content, dependency folders and build outputs are excluded. Selected original source snapshots and their Git metadata are retained in `evidence/source-archive/`, with SHA-256 checks and explicit metadata-only records for withheld files. The archive is not the original Git history and does not provide independent proof of historical authorship.

Keep this repository private while rights, disclosure and personal attribution review remain incomplete. The Pages publication workflow is manually triggered and blocked by the unapproved publication registry. Uploading this tree is not approval to publish it publicly.

```sh
python -m pip install -r requirements-portfolio.txt
python -m pytest tests -q
python scripts/build_site.py
```

The resulting `site/` directory is a local preview build. Original source references continue to point to their original repository and revisions. Source bytes marked withheld are not available in this export; their hashes must not be interpreted as a content review.
