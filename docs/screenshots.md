# Dashboard visual provenance

The portfolio image shows a documentation rendering of `smartscale/dashboard/templates/index.html`, prepared on 22 October 2026. It is an independent presentation artifact, not an internship screenshot or evidence of deployment.

The rendering uses an isolated temporary SQLite database and synthetic records seeded with random seed 42. Operational environment-file loading and outbound Python HTTP requests are disabled. The renderer translates the visible interface labels into English and replaces unsupported hardcoded uptime, model accuracy, response-time and cost-savings claims with unmeasured states. It also replaces the static production host label with `synthetic-demo-host`. The application template itself is unchanged.

To reproduce the temporary HTML preview from the repository root:

```sh
python scripts/render_dashboard_preview.py
python -m http.server 8765 --bind 127.0.0.1 --directory site
```

Open `http://127.0.0.1:8765/_preview/dashboard.html`. The static page uses Chart.js and web fonts from the CDNs already referenced by the original template; these browser assets require network access. It does not serve application API routes. Do not operate the settings controls. The screenshot is a viewport capture of this preview; chart samples are synthetic and their times depend on rendering time. The image file is `docs/assets/dashboard-demo.jpg`.

[Return to the technical work](index.md)
