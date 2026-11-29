(() => {
  "use strict";
  const get = (id) => document.getElementById(id);
  const escape = (value) =>
    String(value).replace(
      /[&<>"']/g,
      (character) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[character],
    );
  const names = {
    native: "Native reuse",
    fresh: "Fresh clone",
    restore: "Complete restore",
    pure: "Receipt adapter",
  };
  const descriptions = {
    native:
      "The unchanged native grader reuses its caller for three consecutive grading calls.",
    fresh:
      "Each native grading call operates on a fresh clone of the same pristine caller.",
    restore:
      "The native grader runs on the caller, then restores the original mutable graph in place.",
    pure: "The receipt constructs its goal separately and reads the saved candidate's state and responses.",
  };
  const componentNames = {
    data: "Database values",
    task: "Task/goal arguments",
    actions: "Action records",
    user_messages: "User bookkeeping",
  };
  const state = {
    caseIndex: 0,
    arm: "native",
    grade: 0,
    domain: "all",
    agent: "all",
    changedOnly: false,
    search: "",
    page: 0,
    witnessIndex: 0,
    kept: [],
    witnessPolicy: "exact",
  };
  const pageSize = 10;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const forcedReduced =
    new URLSearchParams(location.search).get("reduce") === "1";
  const motionReduced = () => forcedReduced || reduced.matches;
  let data,
    timer,
    dataFailed = false,
    dataPromise,
    paused = false,
    playing = false,
    observer,
    witnessObserver,
    witnessTimer,
    witnessPaused = false,
    witnessStep = 0;
  const label = (record) =>
    `${record.agent_label} · ${record.domain === "airline" ? "Airline" : "Retail"} task ${record.task_id}`;
  const toolLabel = (name) => name.replaceAll("_", " ");
  const selected = () => data.cases[state.caseIndex];
  const editing = () => get("ui-content").isContentEditable;

  function syncFontScale() {
    const scale =
      parseFloat(
        document.documentElement.style.getPropertyValue("--font-scale"),
      ) || 1;
    document.body.dataset.largeType = String(scale >= 1.8);
  }
  function syncTheme() {
    const dark = document.documentElement.dataset.theme === "dark";
    get("theme-toggle").setAttribute("aria-pressed", String(dark));
    get("theme-toggle").textContent = dark ? "Light theme" : "Dark theme";
  }
  function ready(value) {
    get("case-search").disabled = !value;
    get("case-filters").disabled = !value;
    get("arm-controls").disabled = !value;
    document
      .querySelectorAll("[data-grade], [data-witness]")
      .forEach((button) => (button.disabled = !value));
    get("replay-grades").disabled = !value;
    get("write-toggles").disabled = !value;
    get("replay-writes").disabled = !value;
    get("pause-writes").disabled = true;
    get("pause-grades").disabled = true;
  }
  function cancelMotion() {
    cancelWitnessMotion();
    clearTimeout(timer);
    timer = undefined;
    paused = false;
    playing = false;
    get("grading-frame").classList.remove("is-replaying", "motion-paused");
    get("pause-grades").disabled = true;
    get("pause-grades").textContent = "Pause";
  }
  function pauseMotion() {
    if (!timer) return;
    clearTimeout(timer);
    timer = undefined;
    paused = true;
    get("grading-frame").classList.add("motion-paused");
    get("pause-grades").textContent = "Resume";
    get("motion-status").textContent = `Paused at call ${state.grade + 1} of 3`;
  }
  function stepMotion() {
    if (state.grade === 2) {
      cancelMotion();
      get("motion-status").textContent =
        "Replay complete. These are the three saved grading calls.";
    } else {
      state.grade++;
      renderGrade();
      get("motion-status").textContent =
        `Replaying saved call ${state.grade + 1} of 3`;
      timer = setTimeout(stepMotion, 1000);
    }
  }
  function playMotion(resume = false) {
    cancelMotion();
    if (selected().status !== "complete") return;
    if (motionReduced()) {
      state.grade = 2;
      renderGrade();
      get("motion-status").textContent =
        "Static final call shown because reduced motion is enabled";
      return;
    }
    if (!resume || state.grade === 2) state.grade = 0;
    playing = true;
    renderGrade();
    get("pause-grades").disabled = false;
    get("motion-status").textContent = "Replaying the three actual saved calls";
    timer = setTimeout(stepMotion, 1000);
  }
  function cancelWitnessMotion() {
    clearTimeout(witnessTimer);
    witnessTimer = undefined;
    witnessPaused = false;
    get("pause-writes").disabled = true;
    get("pause-writes").textContent = "Pause";
    get("action-ribbon").classList.remove("is-replaying", "motion-paused");
  }
  function pauseWitnessMotion() {
    if (!witnessTimer) return;
    clearTimeout(witnessTimer);
    witnessTimer = undefined;
    witnessPaused = true;
    get("action-ribbon").classList.add("motion-paused");
    get("pause-writes").textContent = "Resume";
    get("write-motion-status").textContent =
      `Paused at ${["full trace", "reverse greedy", "exact minimum"][witnessStep]}`;
  }
  function showWitnessStep() {
    chooseWitnessPolicy(["full", "greedy", "exact"][witnessStep], true);
    get("action-ribbon").classList.add("is-replaying");
    if (witnessStep === 2) {
      witnessTimer = undefined;
      get("pause-writes").disabled = true;
      get("write-motion-status").textContent =
        "Replay complete. Full, greedy and exact are saved subset results, not search timings.";
      return;
    }
    get("write-motion-status").textContent =
      `Showing ${["the full trace", "reverse greedy"][witnessStep]}; the next saved choice follows.`;
    witnessTimer = setTimeout(() => {
      witnessStep++;
      showWitnessStep();
    }, 1200);
  }
  function playWitnessMotion(resume = false) {
    if (
      motionReduced() ||
      data.witnesses[state.witnessIndex].status !== "complete"
    )
      return;
    if (!resume) {
      cancelMotion();
      witnessStep = 0;
    }
    witnessPaused = false;
    get("action-ribbon").classList.remove("motion-paused");
    get("pause-writes").disabled = false;
    get("pause-writes").textContent = "Pause";
    showWitnessStep();
  }
  function visibleCases() {
    const term = state.search.trim().toLowerCase();
    return data.cases
      .map((record, index) => ({ record, index }))
      .filter(
        ({ record }) =>
          (state.domain === "all" || record.domain === state.domain) &&
          (state.agent === "all" || record.agent === state.agent) &&
          (!state.changedOnly || record.native_reward_changed) &&
          `${label(record)} ${record.file}`.toLowerCase().includes(term),
      );
  }
  function renderList() {
    const visible = visibleCases();
    const pages = Math.max(1, Math.ceil(visible.length / pageSize));
    state.page = Math.min(state.page, pages - 1);
    if (visible.length && !visible.some((row) => row.index === state.caseIndex))
      state.caseIndex = visible[0].index;
    const start = state.page * pageSize;
    const page = visible.slice(start, start + pageSize);
    if (page.length && !page.some((row) => row.index === state.caseIndex))
      state.caseIndex = page[0].index;
    get("case-list").innerHTML = page
      .map(
        ({ record, index }) =>
          `<li><button type="button" data-case="${index}" aria-pressed="${index === state.caseIndex}">${escape(record.domain === "airline" ? "Airline" : "Retail")} · task ${record.task_id}<small>${escape(record.agent_label)}${record.has_grade_error ? " · retained error" : ""}</small></button></li>`,
      )
      .join("");
    get("case-count").textContent = visible.length
      ? `Episodes ${start + 1}–${Math.min(start + pageSize, visible.length)} of ${visible.length}`
      : "0 matching episodes";
    get("page-count").textContent = `Page ${state.page + 1} / ${pages}`;
    get("previous-page").disabled = state.page === 0 || !visible.length;
    get("next-page").disabled = state.page >= pages - 1 || !visible.length;
    get("empty-cases").hidden = visible.length !== 0;
    get("case-view").hidden = visible.length === 0;
    get("skip-to-case").hidden = visible.length === 0;
    document
      .querySelectorAll("[data-domain]")
      .forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.domain === state.domain),
        ),
      );
    document
      .querySelectorAll("[data-agent]")
      .forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.agent === state.agent),
        ),
      );
    get("changed-only").checked = state.changedOnly;
    if (visible.length) renderCase();
    else cancelMotion();
  }
  function renderGrade() {
    const record = selected();
    if (record.status !== "complete") return;
    const grade = record.arms[state.arm][state.grade];
    get("grading-frame").classList.toggle("is-replaying", playing);
    get("grading-frame").classList.remove("motion-paused");
    document
      .querySelectorAll("[data-grade]")
      .forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(Number(button.dataset.grade) === state.grade),
        ),
      );
    document
      .querySelectorAll("[data-arm]")
      .forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.arm === state.arm),
        ),
      );
    get("arm-description").textContent = descriptions[state.arm];
    if (grade.status !== "complete") {
      get("grading-frame").innerHTML =
        `<div class="notice"><h4>This grading call retained an error</h4><p>${escape(grade.error.type)}: ${escape(grade.error.message)}</p></div>`;
      return;
    }
    const changed = grade.changed_components;
    const diagram = `<div class="frame-diagram"><svg viewBox="0 0 600 150" role="img" aria-label="An explanatory drawing of saved grading call ${state.grade + 1}: the caller graph ${grade.graph_unchanged ? "was preserved" : "changed"}"><path d="M20 28h155v74H20zM26 22h155v74M175 28l6-6" fill="var(--paper)" stroke="var(--accent)" stroke-width="2"/><path d="M47 50h80m-80 16h100m-100 16h60" stroke="var(--ink)" stroke-width="3"/><path d="M270 26h60v76h-60zM286 44h28m-28 16h28m-28 16h16" fill="none" stroke="var(--border)" stroke-width="2"/><path d="M425 28h155v74H425zM431 22h155v74M580 28l6-6" fill="var(--paper)" stroke="var(--accent)" stroke-width="2" ${grade.graph_unchanged ? "" : 'stroke-dasharray="6 4"'}/><path d="M450 50h80m-80 16h100m-100 16h60" stroke="var(--ink)" stroke-width="3"/><path d="M175 65h85m80 0h85M80 125H505" fill="none" stroke="var(--line)" stroke-width="2"/><circle class="frame-flow-mark" cx="80" cy="125" r="6" fill="var(--accent)"/></svg><div class="frame-diagram-labels"><span>Saved caller</span><span>Goal construction</span><span>Caller after grading</span></div></div>`;
    get("grading-frame").innerHTML =
      `${diagram}<div class="frame-objects"><div class="state-object before"><p>Caller before grading</p><code>${escape(grade.data_before.slice(0, 16))}…</code></div><span class="frame-arrow" aria-hidden="true">→</span><div class="state-object"><p>Caller after grading</p><code>${escape(grade.data_after.slice(0, 16))}…</code></div></div><div class="grade-result"><strong>${grade.reward}</strong><div><p>${escape(names[state.arm])} · call ${state.grade + 1}</p><p class="caption">State-and-output reward, not a complete policy verdict</p></div></div><div class="grade-flags"><span><i class="flag-mark ${grade.graph_unchanged ? "" : "changed"}" aria-hidden="true"></i>${grade.graph_unchanged ? "Caller graph preserved" : "Caller graph changed"}</span><span>${changed.length ? escape(changed.map((name) => componentNames[name]).join(", ")) : "No component value changed"}</span></div><p class="caption" style="margin-top:16px">The blue mark explains a saved call; it does not measure runtime. Equal state hashes alone do not establish reference preservation. Full receipt identities are below.</p>`;
  }
  function renderCase() {
    cancelMotion();
    const record = selected();
    get("case-view").setAttribute("aria-busy", "false");
    get("selected-case").textContent = label(record);
    get("case-source").textContent =
      `Archived ${record.file} · trial ${record.trial}`;
    get("case-boundary").textContent =
      `Termination: ${record.termination || "integrity failure"}${record.task_mismatch_fields.length ? `. Active annotation differs in: ${record.task_mismatch_fields.join(", ")}` : ". No active-task field difference recorded"}`;
    const error = record.status !== "complete";
    get("arm-controls").disabled = error;
    document
      .querySelectorAll("[data-grade]")
      .forEach((button) => (button.disabled = error));
    get("replay-grades").disabled = error || motionReduced();
    get("case-integrity-error").hidden = !error;
    get("case-inspection").hidden = error;
    if (error) {
      get("case-integrity-error").innerHTML =
        `<h4>This fixed case retained an integrity error</h4><p>${escape(record.error.type)}: ${escape(record.error.message)}</p>`;
      return;
    }
    renderGrade();
    get("motion-status").textContent = motionReduced()
      ? "Reduced motion: choose a saved call directly. Automatic playback is disabled."
      : "Select a call or replay the saved sequence";
    get("grade-matrix").innerHTML =
      `<div class="table-scroll" role="region" tabindex="0" aria-label="All four methods and their three grading calls"><table><thead><tr><th scope="col">Grading method</th><th scope="col">Call 1</th><th scope="col">Call 2</th><th scope="col">Call 3</th></tr></thead><tbody>${Object.keys(
        names,
      )
        .map(
          (arm) =>
            `<tr class="${arm === state.arm ? "current-arm" : ""}"><th scope="row">${names[arm]}</th>${record.arms[arm].map((grade) => `<td>${grade.status === "complete" ? grade.reward : "Error"}</td>`).join("")}</tr>`,
        )
        .join("")}</tbody></table></div>`;
    get("case-events").innerHTML =
      `<h4>Candidate events</h4><ol class="event-list">${record.events.map((event) => `<li><code>#${event.index}</code> ${escape(toolLabel(event.name))}<small>${escape(event.status)} · ${event.state_changed ? "state value changed" : "same state value"}${event.observation ? ` · ${escape(event.observation)}` : ""}</small></li>`).join("") || "<li>No candidate action was recorded</li>"}</ol>`;
    get("case-receipt").textContent = record.receipt_fields
      ? JSON.stringify(record.receipt_fields, null, 2)
      : "No complete receipt was produced for this case";
  }
  function renderWitnessSelector() {
    get("witness-cases").innerHTML = data.witnesses
      .map(
        (record, index) =>
          `<button type="button" data-witness-case="${index}" aria-pressed="${index === state.witnessIndex}">${escape(record.domain === "airline" ? "Airline" : "Retail")} · task ${record.task_id}<small>${escape(record.agent_label)}${record.status !== "complete" ? " · integrity error" : ""}</small></button>`,
      )
      .join("");
  }
  function renderWitness() {
    const record = data.witnesses[state.witnessIndex];
    renderWitnessSelector();
    get("witness-case-title").textContent = label(record);
    get("witness-source").textContent =
      `One of sixteen fixed inspections · ${record.file} · trial ${record.trial}`;
    const failed = record.status !== "complete";
    document
      .querySelectorAll("[data-witness]")
      .forEach((button) => (button.disabled = failed));
    get("write-toggles").disabled = failed;
    get("replay-writes").disabled = failed || motionReduced();
    if (motionReduced())
      get("write-motion-status").textContent =
        "Reduced motion: choose a saved subset directly. Automatic playback is disabled.";
    get("witness-integrity-error").hidden = !failed;
    get("witness-inspection").hidden = failed;
    if (failed) {
      get("witness-integrity-error").innerHTML =
        `<h4>This fixed inspection retained an integrity error</h4><p>${escape(record.error.type)}: ${escape(record.error.message)}</p>`;
      return;
    }
    const subset = record.subsets.find(
      (row) => JSON.stringify(row.kept) === JSON.stringify(state.kept),
    );
    if (!subset) throw new Error("The selected saved subset is absent");
    document
      .querySelectorAll("[data-witness]")
      .forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.witness === state.witnessPolicy),
        ),
      );
    get("witness-readout").innerHTML =
      `<div><strong>${state.kept.length} / ${record.write_indices.length}</strong><p>Original writes retained</p></div><div><strong>${subset.state_equal ? "Same terminal state" : "Different terminal state"}</strong><p>${subset.errors.length} native error ${subset.errors.length === 1 ? "event" : "events"} retained</p></div>`;
    get("write-toggles").innerHTML =
      `<legend>Toggle the original writes</legend><div>${record.write_indices.map((index) => `<label class="${state.kept.includes(index) ? "kept" : ""}"><input type="checkbox" data-write="${index}" ${state.kept.includes(index) ? "checked" : ""}><span>Index ${index} · ${escape(toolLabel(record.actions[index]))}</span></label>`).join("")}</div>`;
    get("action-ribbon").innerHTML = record.actions
      .map((name, index) => {
        const write = record.write_indices.includes(index),
          kept = !write || state.kept.includes(index);
        return `<div class="action-step ${write ? "write" : ""} ${kept ? "" : "removed"}"><small>#${index} · ${write ? (kept ? "retained write" : "removed write") : "held fixed"}</small><span>${escape(toolLabel(name))}</span></div>`;
      })
      .join("");
    get("subset-errors").innerHTML = subset.errors.length
      ? `<h4>Errors retained in this subset</h4><ul class="event-list">${subset.errors.map((event) => `<li>${escape(toolLabel(event.name))}<small>${escape(event.status)}: ${escape(event.observation)}</small></li>`).join("")}</ul>`
      : "<p>No native error event was recorded for this subset</p>";
    get("subset-table").innerHTML = record.subsets
      .map(
        (row) =>
          `<tr><th scope="row">${row.kept.length ? row.kept.join(", ") : "Empty subset"}</th><td>${row.kept.length}</td><td>${row.state_equal ? "Yes" : "No"}</td><td>${row.errors.length}</td></tr>`,
      )
      .join("");
  }
  function chooseWitnessPolicy(policy, fromReplay = false) {
    if (!fromReplay) cancelMotion();
    const record = data.witnesses[state.witnessIndex];
    if (record.status !== "complete") return;
    state.witnessPolicy = policy;
    state.kept = [
      ...(policy === "full"
        ? record.write_indices
        : policy === "greedy"
          ? record.greedy_indices
          : record.minimum_indices),
    ];
    renderWitness();
  }
  function installObserver() {
    if (observer) observer.disconnect();
    observer = new IntersectionObserver((entries) => {
      if (!entries[0].isIntersecting) pauseMotion();
    });
    observer.observe(document.querySelector(".grading-workbench"));
    if (witnessObserver) witnessObserver.disconnect();
    witnessObserver = new IntersectionObserver((entries) => {
      if (!entries[0].isIntersecting) pauseWitnessMotion();
    });
    witnessObserver.observe(get("witness-inspection"));
  }
  document.addEventListener("focusin", (event) => {
    if (event.target.closest("#ui-editor-modal")) cancelMotion();
  });
  document.addEventListener("click", (event) => {
    if (event.target.closest("#edit-btn")) cancelMotion();
    if (editing()) return;
    if (event.target.closest("#theme-toggle")) {
      const theme =
        document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = theme;
      try {
        localStorage.setItem("verdict-scope-theme", theme);
      } catch {}
      syncTheme();
      return;
    }
    if (event.target.closest("#retry-data")) {
      loadData(true);
      return;
    }
    if (!data) return;
    const button = event.target.closest("button");
    if (!button) return;
    if (button.dataset.case !== undefined) {
      state.caseIndex = Number(button.dataset.case);
      state.grade = 0;
      renderList();
      document.querySelector(`[data-case="${state.caseIndex}"]`).focus();
    } else if (button.dataset.domain) {
      state.domain = button.dataset.domain;
      state.page = 0;
      renderList();
    } else if (button.dataset.agent) {
      state.agent = button.dataset.agent;
      state.page = 0;
      renderList();
    } else if (button.id === "reset-filters") {
      state.search = "";
      state.domain = "all";
      state.agent = "all";
      state.changedOnly = false;
      state.page = 0;
      get("case-search").value = "";
      renderList();
      get("case-search").focus();
    } else if (button.id === "next-page" || button.id === "previous-page") {
      state.page += button.id === "next-page" ? 1 : -1;
      state.caseIndex = visibleCases()[state.page * pageSize].index;
      state.grade = 0;
      renderList();
    } else if (button.dataset.arm) {
      state.arm = button.dataset.arm;
      state.grade = 0;
      renderCase();
    } else if (button.dataset.grade !== undefined) {
      cancelMotion();
      state.grade = Number(button.dataset.grade);
      renderGrade();
      get("motion-status").textContent =
        `Saved grading call ${state.grade + 1}`;
    } else if (button.id === "replay-grades") playMotion();
    else if (button.id === "pause-grades") {
      if (paused) playMotion(true);
      else pauseMotion();
    } else if (button.dataset.witnessCase !== undefined) {
      cancelMotion();
      state.witnessIndex = Number(button.dataset.witnessCase);
      state.witnessPolicy = "exact";
      state.kept = [
        ...(data.witnesses[state.witnessIndex].minimum_indices || []),
      ];
      renderWitness();
      document
        .querySelector(`[data-witness-case="${state.witnessIndex}"]`)
        .focus();
    } else if (button.id === "replay-writes") playWitnessMotion();
    else if (button.id === "pause-writes") {
      if (witnessPaused) playWitnessMotion(true);
      else pauseWitnessMotion();
    } else if (button.dataset.witness)
      chooseWitnessPolicy(button.dataset.witness);
  });
  document.addEventListener("input", (event) => {
    if (editing()) return;
    if (data && event.target.id === "case-search") {
      state.search = event.target.value;
      state.page = 0;
      renderList();
    }
  });
  document.addEventListener("change", (event) => {
    if (editing()) return;
    if (!data) return;
    if (event.target.id === "changed-only") {
      state.changedOnly = event.target.checked;
      state.page = 0;
      renderList();
    } else if (event.target.dataset.write !== undefined) {
      cancelMotion();
      const index = Number(event.target.dataset.write);
      state.kept = event.target.checked
        ? [...state.kept, index].sort((a, b) => a - b)
        : state.kept.filter((value) => value !== index);
      state.witnessPolicy = "custom";
      renderWitness();
      document.querySelector(`[data-write="${index}"]`).focus();
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      pauseMotion();
      pauseWitnessMotion();
    }
  });
  reduced.addEventListener("change", () => {
    document.documentElement.dataset.reducedMotion = String(motionReduced());
    if (data && !editing()) {
      cancelMotion();
      get("replay-grades").disabled =
        motionReduced() || selected().status !== "complete";
      get("replay-writes").disabled =
        motionReduced() ||
        data.witnesses[state.witnessIndex].status !== "complete";
      if (!motionReduced()) return;
      state.grade = 2;
      renderGrade();
      get("motion-status").textContent = "Reduced motion: static final call";
      get("write-motion-status").textContent =
        "Reduced motion: choose a saved subset directly. Automatic playback is disabled.";
    }
  });
  document.addEventListener("ui-font-scale", syncFontScale);
  document.addEventListener("ui-content-restored", () => {
    syncFontScale();
    syncTheme();
    if (data) {
      ready(true);
      get("case-search").value = state.search;
      renderList();
      renderWitness();
      installObserver();
    } else if (dataFailed) {
      get("data-error").hidden = false;
      get("case-view").setAttribute("aria-busy", "false");
      get("case-count").textContent =
        "Saved controls unavailable; static findings remain readable";
      ready(false);
    }
  });
  try {
    document.documentElement.dataset.theme =
      localStorage.getItem("verdict-scope-theme") === "dark" ? "dark" : "light";
  } catch {
    document.documentElement.dataset.theme = "light";
  }
  syncTheme();
  document.documentElement.dataset.reducedMotion = String(motionReduced());
  syncFontScale();
  ready(false);
  function loadData(restoreFocus = false) {
    if (dataPromise) return dataPromise;
    dataFailed = false;
    if (!editing()) {
      get("data-error").hidden = true;
      get("case-view").setAttribute("aria-busy", "true");
      get("case-count").textContent = "Loading the checked saved episodes";
      ready(false);
    }
    dataPromise = fetch("data.json")
      .then((response) => {
        if (!response.ok) throw new Error("Saved data unavailable");
        return response.json();
      })
      .then((payload) => {
        if (
          payload.schema !== "verdict-scope/application-v1" ||
          payload.cases.length !== 330 ||
          payload.witnesses.length !== 16
        )
          throw new Error("Checked application coverage is incomplete");
        data = payload;
        state.kept = [...(data.witnesses[0].minimum_indices || [])];
        if (editing()) return;
        ready(true);
        renderList();
        renderWitness();
        installObserver();
        if (restoreFocus) get("case-search").focus();
      })
      .catch(() => {
        dataFailed = true;
        if (editing()) return;
        get("data-error").hidden = false;
        get("case-view").setAttribute("aria-busy", "false");
        get("case-count").textContent =
          "Saved controls unavailable; static findings remain readable";
        ready(false);
      })
      .finally(() => {
        dataPromise = undefined;
      });
    return dataPromise;
  }
  loadData();
})();
