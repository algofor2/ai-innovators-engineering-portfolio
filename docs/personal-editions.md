# Shared and individual portfolio editions

The default site presents Alperen and Mustafa together. Each daily report has separate contributor views; the selection is retained for the current browser session. Project outputs remain shared technical context, with individual responsibility explicitly unverified until supporting records identify it.

```sh
python scripts/build_site.py --presenter mustafa
python scripts/build_site.py --presenter alperen
python scripts/build_site.py --presenter joint
```

The commands write `site-mustafa/`, `site-alperen/` and `site/` respectively. The last command restores the shared generated Markdown presentation. Each output is a standalone static documentation site. Run publication checks before hosting an output. These commands do not deploy remotely.

For an alternative output directory, add `--site-dir /absolute/path/to/output`. Site generation rewrites the generated overview and journal sources for the selected identity. Build the joint edition last to leave the working sources in their default state.

The two reading perspectives alternate by reporting slot. In the first slot, Alperen has the implementation/data-flow view and Mustafa has the validation/failure-boundary view. In the next slot these switch, continuing across the selected window. Both people therefore have access to implementation and testing-oriented notes. This is an editorial reading sequence, not evidence that either person performed those tasks on those dates. Selected test definitions remain source artifacts rather than execution claims.

Each reporting page includes component technologies, implementation behavior, concrete project output, technical effect, input/output contracts, design tradeoffs, source entry points and any test definitions found in the selected test files. Test definitions are not test execution results. Reporting dates organize retrospective notes; they do not establish the original date of implementation.

The canonical technical descriptions live in `portfolio/daily-technical-facts.json`. Person-specific attribution notes are separate in `portfolio/daily-contributor-drafts.json`. Until supplied records identify responsibility, the personal fields remain unverified. The two editions must not turn one shared output into two independent accomplishments.

[Technical work](index.md) · [Daily journal](timeline.md)
