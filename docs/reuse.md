# Reuse the archive for another internship

The reusable part is the engineering documentation method: problem → implementation → decision → validation → impact → attribution. Another internship should have its own source evidence and contribution records.

## Two reusable layers

| Layer | Current location | Reuse approach |
| --- | --- | --- |
| Reviewer-facing presentation | `portfolio/profile.json`, `scripts/generate_portfolio.py` | Configure the project story and provide actual source-linked case studies |
| Portable dated archive | `scripts/new_internship.py`, `templates/internship/archive.py` | Create a separate archive with its own title, contributors and reporting dates |

The portable starter uses the Python standard library and includes a local site builder plus a build-only GitHub Actions workflow. It does not import SmartScale source, records, metrics, company association or contribution claims.

## Create an independent archive

Run the generator with the actual title, chosen reporting interval and contributor names. The example below is an invocation pattern; its illustrative title and dates are not employment records.

```sh
python scripts/new_internship.py \
  --output /tmp/new-internship-archive \
  --slug next-internship \
  --title "New internship technical archive" \
  --start 2027-01-01 \
  --end 2027-01-30 \
  --author "Your confirmed name"
```

The destination must not exist. The command refuses to overwrite an existing archive. Change the output path to the intended location before using it for real work.

## Generated files

- `profile.json`: title, dates and explicitly supplied contributor names; affiliation and publication start unapproved.
- `activity-records.json`: initially empty; no productive calendar is fabricated.
- `archive.py`: validates records and creates an overview plus dated pages.
- `README.md`: local build, evidence and publication instructions.
- `.github/workflows/archive.yml`: build validation without deployment.

## Capture an authentic daily record

Write the objective, actual work, decisions, components touched, validation performed, observed outcome and next action. Include non-sensitive source references, their hashes and the event date. If the note is retrospective, preserve both the activity date basis and the later writing date in the narrative.

An unsupported date is a reporting slot, not attendance. A contributor-reported result remains unverified until independently reviewed. A quantitative claim requires raw-result provenance and must not be inferred from line counts or a screenshot.

## Turn each substantial project into a case study

Use the project brief to explain the problem quickly. Choose two or three concrete technical questions for deeper analysis. Show the actual data/control flow, one behavior or edge case, the tradeoff, validation evidence and a realistic limitation. Tie personal ownership to source records before using first-person resume claims.

Do not duplicate the same narrative under multiple employers. Reuse the framework and presentation; rebuild the engineering story from the new internship's own evidence.
