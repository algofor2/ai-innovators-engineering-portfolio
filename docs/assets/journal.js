(() => {
  const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const pad = n => String(n).padStart(2, "0");
  const isoDate = (y, m, d) => `${y}-${pad(m + 1)}-${pad(d)}`;
  function node(tag, text, cls) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  }
  async function initialize() {
    const root = document.getElementById("engineering-calendar");
    if (!root || root.dataset.ready) return;
    root.dataset.ready = "true";
    try {
      const response = await fetch(root.dataset.calendarSource);
      if (!response.ok) throw new Error("Calendar data unavailable");
      const data = await response.json();
      const reports = new Map(data.reports.map(record => [record.date, record]));
      const start = data.period.start, end = data.period.end;
      let year = Number(start.slice(0, 4)), month = Number(start.slice(5, 7)) - 1, selected = start, fullPeriod = true;
      const shell = node("div", "", "journal-shell");
      const calendar = node("section", "", "journal-calendar");
      calendar.setAttribute("aria-label", "Thirty-day engineering reporting calendar");
      const panel = node("section", "", "journal-detail"); panel.setAttribute("aria-live", "polite");
      const header = node("div", "", "journal-header");
      const previous = node("button", "←", "journal-arrow"); previous.type = "button"; previous.setAttribute("aria-label", "Previous reporting month");
      const heading = node("h3");
      const next = node("button", "→", "journal-arrow"); next.type = "button"; next.setAttribute("aria-label", "Next reporting month");
      header.append(previous, heading, next);
      const shortcuts = node("div", "", "journal-shortcuts");
      const allDays = node("button", "All 30 days"); allDays.type = "button";
      allDays.addEventListener("click", () => {fullPeriod = true; render();}); shortcuts.append(allDays);
      [...new Set(data.reports.map(record => record.date.slice(0, 7)))].forEach(key => {
        const targetYear = Number(key.slice(0, 4)), targetMonth = Number(key.slice(5, 7)) - 1;
        const button = node("button", `${months[targetMonth]} ${targetYear}`); button.type = "button";
        button.addEventListener("click", () => {year = targetYear; month = targetMonth; fullPeriod = false; render();});
        shortcuts.append(button);
      });
      const grid = node("div", "", "journal-grid");
      const available = data.reports.filter(record => record.kind !== "evidence-pending").length;
      calendar.append(node("p", "29 JUN — 28 JUL 2026", "journal-period"), header, shortcuts, grid,
        node("p", "Selected date · Reporting slot · Outside the reporting window", "journal-legend"),
        node("p", `Dated activity evidence: ${available} / 30 days. Review agendas do not count as completed activity.`, "journal-coverage"));
      shell.append(calendar, panel); root.replaceChildren(shell);
      function detail(iso) {
        const record = reports.get(iso);
        if (!record) return;
        selected = iso;
        const pending = record.kind === "evidence-pending";
        panel.replaceChildren(node("p", `DAY ${pad(record.day)} / 30 · ${iso}`, "journal-date"));
        panel.append(node("span", pending ? "Retrospective notes · activity date unverified" : "Dated source record", "journal-badge"), node("h3", record.title), node("p", record.technologies, "journal-technologies"), node("p", record.summary));
        if (pending) {
          const sections = [["Concrete project output", record.concrete_output], ["Technical effect", record.technical_effect], ["Validation approach", record.validation_agenda]];
          sections.forEach(([title, text], index) => {
            const item = node("details", "", "journal-agenda"); item.open = index === 0;
            item.append(node("summary", title), node("p", text)); panel.append(item);
          });
        } else {
          const work = node("div", "", "journal-work");
          record.tasks.forEach((task, index) => {
            const item = node("details"); item.open = index === 0;
            item.append(node("summary", task.title), node("p", task.impact)); work.append(item);
          });
          panel.append(work, node("p", record.metrics));
        }
        const link = node("a", "Open the full daily report →", "journal-open");
        link.href = new URL(`../days/${iso}/`, location.href).href;
        panel.append(link, node("p", "Source artifacts, decisions, validation, attribution and follow-up are organized in the daily report.", "journal-panel-note"));
        grid.querySelectorAll("button[data-date]").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.date === selected)));
      }
      function render() {
        heading.textContent = fullPeriod ? "29 June – 28 July" : `${months[month]} ${year}`;
        previous.disabled = fullPeriod || `${year}-${pad(month + 1)}` <= start.slice(0, 7);
        next.disabled = fullPeriod || `${year}-${pad(month + 1)}` >= end.slice(0, 7);
        grid.replaceChildren();
        ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].forEach(day => grid.append(node("span", day, "journal-weekday")));
        const firstVisible = fullPeriod ? new Date(Number(start.slice(0, 4)), Number(start.slice(5, 7)) - 1, Number(start.slice(8, 10))) : new Date(year, month, 1);
        const offset = (firstVisible.getDay() + 6) % 7;
        for (let i = 0; i < offset; i++) grid.append(node("span"));
        const visible = fullPeriod ? data.reports.map(record => record.date) : Array.from({length: new Date(year, month + 1, 0).getDate()}, (_, index) => isoDate(year, month, index + 1));
        for (const iso of visible) {
          const day = Number(iso.slice(8, 10)), labelMonth = Number(iso.slice(5, 7)) - 1, record = reports.get(iso);
          const button = node("button", String(day), `journal-day ${record ? "reporting-slot" : "outside-period"}`);
          button.type = "button"; button.dataset.date = iso; button.disabled = !record;
          if (fullPeriod) button.append(node("small", months[labelMonth].slice(0, 3), "journal-day-month"));
          button.setAttribute("aria-label", `${day} ${months[labelMonth]} ${year}: ${record ? `Day ${record.day}, ${record.title}, ${record.kind === "evidence-pending" ? "activity evidence pending" : "dated source record"}` : "outside reporting period"}`);
          button.setAttribute("aria-pressed", String(iso === selected));
          button.addEventListener("click", () => detail(iso)); grid.append(button);
        }
        const prefix = `${year}-${pad(month + 1)}`;
        if (!fullPeriod && !selected.startsWith(prefix)) selected = data.reports.find(record => record.date.startsWith(prefix)).date;
        detail(selected);
      }
      previous.addEventListener("click", () => {month--; if (month < 0) {month = 11; year--;} render();});
      next.addEventListener("click", () => {month++; if (month > 11) {month = 0; year++;} render();});
      render();
    } catch (error) {
      root.replaceChildren(node("p", "The calendar could not be loaded. Use the dated report index below.")); delete root.dataset.ready;
    }
  }
  if (typeof document$ !== "undefined") document$.subscribe(initialize);
  else if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", initialize);
  else initialize();
})();


// Preserve the selected contributor while navigating the shared archive.
(() => {
  function initializeContributor() {
    document.querySelectorAll('.joint-author-reports').forEach(root => {
      const select = root.querySelector('select');
      if (!select || select.dataset.ready) return;
      select.dataset.ready = 'true';
      let saved = null;
      try { saved = sessionStorage.getItem('smartscale-contributor'); } catch (_) {}
      if (saved === 'alperen' || saved === 'mustafa') select.value = saved;
      function update() {
        root.querySelectorAll('[data-presenter]').forEach(panel => {panel.hidden = panel.dataset.presenter !== select.value;});
        try { sessionStorage.setItem('smartscale-contributor',select.value); } catch (_) {}
      }
      select.addEventListener('change',update);
      update();
    });
  }
  if (typeof document$ !== 'undefined') document$.subscribe(initializeContributor);
  else if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',initializeContributor);
  else initializeContributor();
})();
