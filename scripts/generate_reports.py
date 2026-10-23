"""Generate deterministic draft Markdown and professional review PDFs."""
import argparse
import html
from pathlib import Path
from common import ROOT, read, write
from validate_evidence import validate

TITLE = "AI Engineering Internship: Technical Work, Research, and Engineering Impact"

def sections():
    return [
        ("1. Cover and author information", "Intended contributors: Alperen Sümeroğlu and Mustafa Şenoğlu. The user confirmed Mustafa’s display spelling on 23 October 2026; GitHub account confirmation remains pending. Independently authored archive. DRAFT - NOT CLEARED FOR PUBLICATION. Revised 22 October 2026. Reporting window: 29 June–28 July 2026, inclusive (30 calendar days)."),
        ("2. Executive summary", "SmartScale is an existing resource-scaling advisory codebase with telemetry collection, SQLite storage, AI-provider requests, notifications and Flask/React dashboards. Two source snapshots are available. No supplied record verifies individual internship affiliation, production deployment or measured improvement. This report documents source evidence and its limits rather than asserting missing accomplishments."),
        ("3. Internship context and scope", "The requested reporting window is 29 June–28 July 2026, inclusive. Microsoft Türkiye / AI Innovation affiliation and each contributor’s actual employment dates remain pending separate confirmation. A user-selected archive window is not an employment attestation. This is not an official Microsoft report. No non-public company architecture, customer dataset or internal workload is included as evidence. The original repository remains rights-pending."),
        ("4. Engineering objectives", "Source-level objective: summarize VPS resource observations and provide scaling advice. Portfolio objective: connect artifacts to claims, preserve unknown attribution, create offline reproduction tooling and prevent unsupported metrics from appearing as verified results. These portfolio objectives were reconstructed after the requested internship period."),
        ("5. Technical environment", "Existing source uses Python, psutil, Flask, SQLite, requests, schedule, python-telegram-bot, pandas and NumPy, with React/Vite UI assets. Provider adapters reference Groq, OpenAI and Anthropic; these references do not establish real service usage. Historical hardware, dependency resolution and deployment configuration are not measured. New experiment provenance records its actual local interpreter and platform."),
        ("6. Project overview", "The collector samples host resource data, builds summaries and persists records. Main schedules hourly advisory analysis and nightly retention. Notification adapters communicate recommendations, while a DigitalOcean adapter represents consequential operations. Current source and older README descriptions differ. The current threshold/debounce implementation is the basis of this review, not the older z-score description."),
        ("7. Weekly activity timeline", "E01: 22 June 2026 initial source commit. E02: 30 July 2026 revised dashboard and scaling source. Both name Mustafa as Git author. These are snapshot dates, not daily attendance records. Both commits fall outside the selected 29 June–28 July window. Thirty date pages and five weekly reviews organize an editorial source-review agenda, revised 22 October. No dated activity inside this exact window is established, and no personal learning progression is inferred."),
        ("8. System architecture", "Collector -> policy and SQLite -> latest-summary lock -> scheduler -> AI advisory -> notifications -> approval path -> cloud adapter. SQLite also serves the Flask dashboard and retention job. React includes synthetic fallback values; Flask seeded empty storage at the audited baseline; post-internship maintenance now makes that write opt-in, with a false default. Figure 1 presents these source-level components. It is not a production infrastructure diagram."),
        ("9. Research and engineering methodology", "Use source hashes and Git snapshots for artifact identity. Keep internship activity, public reconstruction, post-internship experiment, reflection and pending verification distinct. Compare implementation behavior with official API documentation [1-3]. A passing unit test validates a specified behavior under test conditions, not universal reliability or production readiness."),
        ("10. Individual contributions", "Historical baseline: Mustafa has two authored commits and Alperen has zero, based on Git metadata. This says nothing about total engineering effort. Alperen's local configuration identifies his name and username. Task ownership, reviews, PRs and personal responsibility remain pending. No new generated artifact is committed under either person's identity by this automation."),
        ("11. Collaborative engineering work", "No supplied review, meeting, assignment or coauthorship record supports a shared task allocation. Shared design reasoning and integration responsibility remain unknown. The collaboration process now defines separate branches, cross-review and evidence fields, but it must not be presented as a process already followed during the internship."),
        ("12. Experiments and benchmarks", "The new offline reconstruction generates seeded synthetic CPU/RAM inputs and measures Python threshold/debounce calls. It never contacts cloud or model providers. All timings, configuration, workload hash, platform, revision, dirty flag and source hash are exported. This is a reproducible post-internship experiment; raw measurements remain unverified and are not production inference benchmarks."),
        ("13. Performance and impact analysis", "Latency, throughput, tokens per second, cold start, resource efficiency, cost savings and real service success rate for SmartScale are Not measured. Table 1 distinguishes metric availability. Historical documents make conflicting test-count claims. The independent synthetic plot illustrates local policy call timing only. A reduction uses 100*(baseline-new)/baseline with a finite positive baseline, matched conditions and explicit uncertainty. No improvement percentage is asserted."),
        ("14. Challenges and lessons from source review", "Observed review challenges include documentation drift, mock-versus-real data ambiguity, provider failure boundaries and incomplete attribution. These are reviewer findings, not personal memories. Decisions worth validating include scale-in's CPU-only condition, action vocabulary across modules, authorization replay protection and SQLite contention under retention and reads."),
        ("15. Final outcomes", "Available outcomes are an inspectable source archive and post-internship evidence/reproduction infrastructure. Independent maintenance makes demo seeding opt-in, clarifies rate-limit fallback diagnostics and aligns translation-stale assertions. An equivalence test checks the reconstructed policy against the actual source. These are not internship accomplishments. Production deployment, internship impact and individual responsibilities remain unverified. Local build/test outcomes are recorded separately in reports/generated/verification.md so this source does not hard-code a test success claim."),
        ("16. Personal engineering reflections", "No first-person reflection is manufactured. Each contributor should provide a decision they personally made, alternatives, supporting evidence and a lesson. Reflection review prompts are kept in contributor directories. A truthful interview should explicitly acknowledge unknown ownership and distinguish later analysis from internship work."),
        ("17. Future work", "Confirm individual internship dates and affiliation through non-sensitive attestations. Verify Mustafa's account, rights and original asset provenance. Review tracked operational files and history before a sanitized export. Isolate demo data, run real representative workloads, record hardware/repetitions and obtain author-approved task ownership before making career impact claims."),
        ("18. Bibliography", "[1] psutil project, psutil documentation: https://psutil.readthedocs.io/stable/index.html . [2] SQLite, Write-Ahead Logging: https://www.sqlite.org/wal.html . [3] Pallets, Deploying to Production: https://flask.palletsprojects.com/en/stable/deploying/ . Official technology references; accessed 21 October 2026. These do not verify internship affiliation."),
        ("19. Appendices and artifact index", "Primary artifacts: evidence/source-inventory.json; evidence/activity-manifest.yaml; evidence/contribution-manifest.yaml; evidence/publication-review.yaml; projects/backend-infrastructure/README.md; benchmarks/methodology.md; benchmarks/raw-results/policy.json; reports/generated/metrics.json; reports/generated/verification.md. Reporting scope: evidence/reporting-period.json. Editorial agenda: evidence/review-agenda.json. Monthly synthesis: docs/monthly-review.md. Daily index: docs/timeline.md. Source baseline: e38b8e4367f62ed832cd0e4424b69d890f46a9d2. Original remote: https://github.com/MicrosoftAinnavators/AI-Powered-Resource-Scaling-Advisor . Linking this remote is not evidence of endorsement or current public accessibility.")
    ]

def pdf(path, title, content, plot=False, compact=False):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.units import inch
    from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak, Table, TableStyle, KeepTogether
    from reportlab.platypus.tableofcontents import TableOfContents
    from reportlab.graphics.shapes import Drawing, Rect, String, Line
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    # Bundled ReportLab Vera provides stable embedded Unicode glyphs.
    import reportlab
    fontdir = Path(reportlab.__file__).parent/"fonts"
    pdfmetrics.registerFont(TTFont("Archive", str(fontdir/"Vera.ttf")))
    pdfmetrics.registerFont(TTFont("ArchiveBold", str(fontdir/"VeraBd.ttf")))
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ArchiveBody", fontName="Archive", fontSize=10, leading=16, spaceAfter=12, textColor=colors.HexColor("#243c48")))
    styles.add(ParagraphStyle(name="ArchiveTitle", fontName="ArchiveBold", fontSize=27, leading=34, spaceAfter=24, textColor=colors.HexColor("#163444")))
    styles.add(ParagraphStyle(name="ArchiveHead", fontName="ArchiveBold", fontSize=15, leading=21, spaceBefore=14, spaceAfter=13, keepWithNext=True, textColor=colors.HexColor("#126577")))
    class Report(BaseDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph) and flowable.style.name == "ArchiveHead":
                label = flowable.getPlainText()
                key = "section-" + label.split('.')[0]
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(label, key, 0, False)
                self.notify("TOCEntry", (0, label, self.page, key))
    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor("#d6e2e6")); canvas.line(48, 45, 547, 45)
        canvas.setFont("Archive", 8); canvas.setFillColor(colors.HexColor("#506673"))
        canvas.drawString(48, 31, "INDEPENDENT ARCHIVE / DRAFT / DISCLOSURE REVIEW PENDING")
        canvas.drawRightString(547, 31, str(doc.page))
    doc = Report(str(path), pagesize=(595,842), rightMargin=48,leftMargin=48,topMargin=52,bottomMargin=62,title=title,author="Intended contributors; author review pending")
    doc.addPageTemplates(PageTemplate(id="report", frames=Frame(48,62,499,728,id="body",leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0), onPage=footer))
    story = [Spacer(1,60), Paragraph("ENGINEERING EVIDENCE ARCHIVE",styles["ArchiveHead"]), Paragraph(html.escape(title),styles["ArchiveTitle"]), Paragraph("Alperen Sümeroğlu &amp; Mustafa Şenoğlu",styles["ArchiveBody"]), Paragraph("Review draft · 22 October 2026<br/>Identity, affiliation and rights confirmation pending.<br/>Not an official Microsoft publication.",styles["ArchiveBody"]), PageBreak(), Paragraph("Contents",styles["ArchiveTitle"])]
    toc = TableOfContents(); toc.levelStyles=[ParagraphStyle(name="TOC", fontName="Archive",fontSize=9,leading=14,spaceAfter=5)]
    story += [toc, PageBreak()]
    if compact:
        story = [Paragraph(html.escape(title), styles["ArchiveTitle"]), Paragraph("Individual evidence summary / DRAFT / 22 October 2026", styles["ArchiveBody"])]
    for heading,text in content:
        story.append(Paragraph(html.escape(heading),styles["ArchiveHead"]))
        story.append(Paragraph(html.escape(text),styles["ArchiveBody"]))
        if heading.startswith("8."):
            drawing = Drawing(490,130)
            for i,label in enumerate(["Collect", "Policy / DB", "AI advisory", "Notify / approve"]):
                x = 5+i*123
                drawing.add(Rect(x,55,115,40,fillColor=colors.HexColor("#e8f1f4"),strokeColor=colors.HexColor("#167d9a")))
                drawing.add(String(x+7,71,label,fontName="Archive",fontSize=9))
                if i<3:drawing.add(Line(x+115,75,x+123,75,strokeColor=colors.HexColor("#167d9a")))
            drawing.add(String(5,30,"Figure 1. Simplified source-level advisory flow; deployment unverified.",fontName="Archive",fontSize=8))
            story.append(drawing)
        if heading.startswith("13."):
            rows=[["Metric group", "Evidence status"],["Production performance / efficiency", "Not measured"],["Historical authored commits", "2 Mustafa / 0 Alperen"],["Shared engineering outcomes", "Pending evidence"],["Independent synthetic experiment", "Raw / unverified"]]
            table = Table(rows,colWidths=[280,219]); table.setStyle(TableStyle([("FONTNAME",(0,0),(-1,-1),"Archive"),("FONTSIZE",(0,0),(-1,-1),9),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#163444")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#edf3f5"),colors.white]),("BOTTOMPADDING",(0,0),(-1,-1),10),("TOPPADDING",(0,0),(-1,-1),10)]))
            story += [table,Spacer(1,8),Paragraph("Table 1. Available evidence does not support production impact claims.",styles["ArchiveBody"])]
            if plot and (ROOT/"benchmarks/raw-results/policy.json").exists():
                raw=read("benchmarks/raw-results/policy.json"); d=Drawing(490,190); maximum=max(r["p95_ns"] for r in raw["runs"])
                for i,r in enumerate(raw["runs"][:5]):
                    y=150-i*26;d.add(String(0,y+3,f"Run {i+1}",fontName="Archive",fontSize=8));d.add(Rect(50,y,300*r["p95_ns"]/maximum,16,fillColor=colors.HexColor("#167d9a"),strokeColor=None));d.add(String(365,y+3,f"{r['p95_ns']:.0f} ns",fontName="Archive",fontSize=8))
                d.add(String(0,5,"Figure 2. Synthetic policy P95 call latency; post-internship, raw/unverified.",fontName="Archive",fontSize=8));story.append(d)
        if heading.startswith("18."):
            for label,url in [("[1] psutil documentation","https://psutil.readthedocs.io/stable/index.html"),("[2] SQLite WAL","https://www.sqlite.org/wal.html"),("[3] Flask deployment","https://flask.palletsprojects.com/en/stable/deploying/")]:
                story.append(Paragraph(f'<link href="{url}" color="#126577">{label}</link>',styles["ArchiveBody"]))
        if heading.startswith("19."):
            story.append(Paragraph('<link href="https://github.com/MicrosoftAinnavators/AI-Powered-Resource-Scaling-Advisor" color="#126577">Original repository remote (rights review pending)</link>',styles["ArchiveBody"]))
    doc.multiBuild(story)

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--release",action="store_true");args=parser.parse_args()
    validate(publication=args.release)
    (ROOT/"reports/joint-final-report").mkdir(parents=True, exist_ok=True)
    (ROOT/"reports/individual-reports").mkdir(parents=True, exist_ok=True)
    content=sections()
    md="# "+TITLE+"\n\n> DRAFT - NOT CLEARED FOR PUBLICATION\n\n"+"\n\n".join("## "+h+"\n\n"+t for h,t in content)+"\n"
    (ROOT/"reports/joint-final-report/report.md").write_text(md)
    (ROOT/"docs/report.md").write_text(md)
    out=ROOT/"reports/generated";out.mkdir(exist_ok=True)
    pdf(out/"joint-report-draft.pdf",TITLE,content,plot=True)
    for key,name in [("alperen","Alperen Sümeroğlu"),("mustafa","Mustafa Şenoğlu")]:
        text = ("Local Git configuration identifies Alperen Sümeroğlu and the username alperensumeroglu. No historical commit at the audited baseline is authored by this identity. Individual implementation responsibility is not established." if key == "alperen" else "The user-confirmed display name is Mustafa Şenoğlu. Both supplied historical commits retain the author string Mustafa Senoglu; GitHub account confirmation remains pending. Snapshot authorship supports discussion of repository changes but does not establish sole implementation responsibility.") + " Individual Microsoft affiliation, role and internship dates remain pending verification. Production performance and measured personal impact are not established."
        body=[("1. Evidence profile",text.replace("#", "")),("2. Technical scope", "SmartScale source-level architecture can be discussed as repository context. Individual responsibility, learning progression and measured personal impact require author attestation. No company production responsibility is inferred."),("3. Verification and reflection", "Confirm individual role, dates, account ownership and task evidence. Replace editorial prompts with author-approved reflections. This report is a draft record of evidence limits, not a verified employment statement.")]
        summary="# "+name+" · Individual summary\n\n"+"\n\n".join("## "+h+"\n\n"+t for h,t in body)+"\n"
        (ROOT/f"reports/individual-reports/{key}.md").write_text(summary)
        pdf(out/f"{key}-summary-draft.pdf",name+" · Evidence summary",body,compact=True)
    print("Generated joint and individual review drafts; no publication approval implied.")

if __name__ == "__main__": main()
