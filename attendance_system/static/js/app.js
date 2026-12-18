// Small progressive-enhancement helpers (the app works without JS except these conveniences).
document.addEventListener("DOMContentLoaded", () => {
  // Confirm before destructive actions: <form data-confirm="Are you sure?">
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => { if (!confirm(form.dataset.confirm)) e.preventDefault(); });
  });

  // Dismiss flash messages
  document.querySelectorAll(".flash .close").forEach((b) => b.addEventListener("click", () => b.parentElement.remove()));

  // Tabs: <button class="tab" data-tab="id"> ... <div class="tab-panel" id="id">
  const tabs = document.querySelectorAll(".tab[data-tab]");
  const activate = (id) => {
    tabs.forEach((t) => t.classList.toggle("active", t.dataset.tab === id));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === id));
    history.replaceState(null, "", "#" + id);
  };
  tabs.forEach((t) => t.addEventListener("click", () => activate(t.dataset.tab)));
  if (tabs.length) {
    const wanted = location.hash.slice(1);
    activate([...tabs].some((t) => t.dataset.tab === wanted) ? wanted : tabs[0].dataset.tab);
  }

  // Attendance sheet: "mark all" buttons + live counters
  const sheet = document.getElementById("attendance-form");
  if (sheet) {
    const counters = {};
    ["present", "late", "absent", "excused", "unmarked"].forEach((k) => (counters[k] = document.getElementById("count-" + k)));
    const refresh = () => {
      const rows = sheet.querySelectorAll("tr[data-student]");
      const c = { present: 0, late: 0, absent: 0, excused: 0, unmarked: 0 };
      rows.forEach((r) => { const ch = r.querySelector("input[type=radio]:checked"); c[ch ? ch.value : "unmarked"]++; });
      Object.keys(c).forEach((k) => counters[k] && (counters[k].textContent = c[k]));
    };
    document.querySelectorAll("[data-mark-all]").forEach((btn) =>
      btn.addEventListener("click", () => {
        sheet.querySelectorAll("tr[data-student]").forEach((r) => {
          const radio = r.querySelector(`input[value="${btn.dataset.markAll}"]`);
          if (radio) radio.checked = true;
        });
        refresh();
      }));
    sheet.addEventListener("change", refresh);
    refresh();
    sheet.addEventListener("submit", (e) => {
      if (document.getElementById("count-unmarked").textContent !== "0" &&
          !confirm("Some students are not marked and will be skipped. Save anyway?")) e.preventDefault();
    });
  }
});
