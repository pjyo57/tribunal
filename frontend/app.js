(() => {
  "use strict";

  const state = {
    cases: [],
    originalCase: null,
    currentCase: null,
    editing: false,
    busy: false,
    caseLoading: false,
    executionMode: null,
    executionModeIssue: null,
    liveAccessToken: null,
    activeRun: null,
    runFactMap: new Map(),
    tribunalConfig: null,
    selectedVersion: "version_1",
  };

  const dom = {};
  let fieldCounter = 0;

  class RequestError extends Error {
    constructor(message, options = {}) {
      super(message);
      this.name = "RequestError";
      this.status = options.status ?? null;
      this.details = Array.isArray(options.details) ? options.details : [];
    }
  }

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", () => {
      cacheDom();
      bindEvents();
      initialize();
    });
  }

  function cacheDom() {
    dom.modeBadge = document.getElementById("mode-badge");
    dom.modeNote = document.getElementById("mode-note");
    dom.liveAccessTokenBox = document.getElementById("live-access-token");
    dom.liveAccessTokenInput = document.getElementById("live-access-token-input");
    dom.caseSelect = document.getElementById("case-select");
    dom.historyButton = document.getElementById("history-button");
    dom.bannerRegion = document.getElementById("banner-region");
    dom.chargeMeta = document.getElementById("charge-meta");
    dom.editChargeButton = document.getElementById("edit-charge-button");
    dom.resetChargeButton = document.getElementById("reset-charge-button");
    dom.chargeContent = document.getElementById("charge-content");
    dom.versionOptions = document.getElementById("version-options");
    dom.versionModels = document.getElementById("version-models");
    dom.conveneButton = document.getElementById("convene-button");
    dom.conveneHint = document.getElementById("convene-hint");
    dom.runLoading = document.getElementById("run-loading");
    dom.loadingModeNote = document.getElementById("loading-mode-note");
    dom.resultsSection = document.getElementById("results-section");
    dom.resultsHeading = document.getElementById("results-heading");
    dom.runSummary = document.getElementById("run-summary");
    dom.runSnapshotDetails = document.getElementById("run-snapshot-details");
    dom.runSnapshotContent = document.getElementById("run-snapshot-content");
    dom.advocatesContent = document.getElementById("advocates-content");
    dom.judgesContent = document.getElementById("judges-content");
    dom.reflectionInput = document.getElementById("reflection-input");
    dom.historyDialog = document.getElementById("history-dialog");
    dom.historyContent = document.getElementById("history-content");
    dom.historyCloseButton = document.getElementById("history-close-button");
    dom.factDialog = document.getElementById("fact-dialog");
    dom.factTitle = document.getElementById("fact-title");
    dom.factText = document.getElementById("fact-text");
    dom.factSource = document.getElementById("fact-source");
    dom.factCloseButton = document.getElementById("fact-close-button");
  }

  function bindEvents() {
    dom.caseSelect.addEventListener("change", () => {
      const caseId = dom.caseSelect.value;
      if (caseId && !state.busy && !state.caseLoading) {
        loadCase(caseId);
      }
    });

    dom.editChargeButton.addEventListener("click", () => {
      if (!state.currentCase || state.busy || state.caseLoading) return;
      state.editing = !state.editing;
      renderCharge();
      updateControls();
    });

    dom.resetChargeButton.addEventListener("click", () => {
      if (!state.originalCase || state.busy || state.caseLoading) return;
      state.currentCase = cloneData(state.originalCase);
      state.editing = false;
      clearBanner();
      renderCharge();
      updateChargeMeta();
      updateControls();
      showBanner("info", "Charge sheet reset", {
        paragraphs: ["The editor now matches the case record loaded from the server."],
      });
    });

    if (dom.liveAccessTokenInput) {
      dom.liveAccessTokenInput.addEventListener("input", () => {
        state.liveAccessToken = dom.liveAccessTokenInput.value || null;
      });
    }
    dom.conveneButton.addEventListener("click", handleConvene);
    dom.historyButton.addEventListener("click", openHistory);
    dom.historyCloseButton.addEventListener("click", closeHistory);
    dom.factCloseButton.addEventListener("click", () => dom.factDialog.close());

    bindDialogBackdrop(dom.historyDialog);
    bindDialogBackdrop(dom.factDialog);
  }

  function bindDialogBackdrop(dialog) {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) {
        dialog.close();
      }
    });
  }

  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    if (props.className) node.className = props.className;
    if (props.text !== undefined && props.text !== null) {
      node.textContent = String(props.text);
    }
    if (props.attrs) {
      for (const [key, value] of Object.entries(props.attrs)) {
        if (value === undefined || value === null || value === false) continue;
        node.setAttribute(key, value === true ? "" : String(value));
      }
    }
    if (props.on) {
      for (const [eventName, handler] of Object.entries(props.on)) {
        node.addEventListener(eventName, handler);
      }
    }
    appendChildren(node, children);
    return node;
  }

  function appendChildren(node, children) {
    for (const child of children.flat(Infinity)) {
      if (child === null || child === undefined || child === false) continue;
      if (child instanceof Node) {
        node.append(child);
      } else {
        node.append(document.createTextNode(String(child)));
      }
    }
  }

  function clearNode(node) {
    node.replaceChildren();
  }

  function cloneData(value) {
    return JSON.parse(JSON.stringify(value));
  }

  function safeText(value) {
    if (value === null || value === undefined) return "";
    return String(value);
  }

  function normalizeExecutionMode(value) {
    if (typeof value !== "string") return null;
    const normalized = value.trim().toLowerCase();
    return normalized === "mock" || normalized === "live" ? normalized : null;
  }

  function resolveExecutionMode(health, config) {
    const healthAvailable = Boolean(health && health.available);
    const configAvailable = Boolean(config && config.available);
    const healthMode = healthAvailable
      ? normalizeExecutionMode(health.value)
      : null;
    const configMode = configAvailable
      ? normalizeExecutionMode(config.value)
      : null;
    if (
      (healthAvailable && healthMode === null) ||
      (configAvailable && configMode === null)
    ) {
      return { mode: null, issue: "unsupported", source: null };
    }
    if (healthAvailable && configAvailable) {
      if (healthMode !== configMode) {
        return { mode: null, issue: "conflict", source: null };
      }
      return { mode: healthMode, issue: null, source: "health" };
    }
    if (configAvailable) {
      return { mode: configMode, issue: null, source: "config" };
    }
    if (healthAvailable) {
      return { mode: healthMode, issue: null, source: "health" };
    }
    return { mode: null, issue: "unavailable", source: null };
  }

  function executionModeIssueMessage(issue) {
    if (issue === "conflict") {
      return "The health check and Tribunal configuration reported different execution modes. Runs are disabled until a consistent supported mode is confirmed.";
    }
    if (issue === "unsupported") {
      return "The server reported an unsupported execution mode. Runs are disabled until a supported mode (mock or live) is confirmed.";
    }
    return "The execution mode could not be confirmed from the health check or Tribunal configuration. Runs are disabled until a supported mode is confirmed.";
  }

  function formatTimestamp(value) {
    if (!value) return "Not recorded";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return safeText(value);
    try {
      return new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(date);
    } catch (_error) {
      return date.toLocaleString();
    }
  }

  function scrollToElement(element) {
    if (!element) return;
    const reduce =
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    element.scrollIntoView({
      behavior: reduce ? "auto" : "smooth",
      block: "start",
    });
  }

  function clearBanner() {
    clearNode(dom.bannerRegion);
  }

  function showBanner(kind, title, options = {}) {
    const paragraphs = Array.isArray(options.paragraphs)
      ? options.paragraphs.filter(Boolean)
      : [];
    const items = Array.isArray(options.items) ? options.items.filter(Boolean) : [];
    const actions = Array.isArray(options.actions) ? options.actions : [];

    const box = el("div", {
      className: `banner banner--${kind}`,
      attrs: { role: kind === "error" ? "alert" : "status" },
    });
    box.append(el("p", { className: "banner-title", text: title }));

    for (const paragraph of paragraphs) {
      box.append(el("p", { text: paragraph }));
    }
    if (items.length) {
      const list = el("ul");
      for (const item of items) {
        list.append(el("li", { text: item }));
      }
      box.append(list);
    }
    if (actions.length) {
      const actionRow = el("div", { className: "banner-actions" });
      for (const action of actions) {
        actionRow.append(
          el("button", {
            className: `button button--small ${action.className || ""}`.trim(),
            text: action.label,
            attrs: { type: "button" },
            on: { click: action.onClick },
          })
        );
      }
      box.append(actionRow);
    }
    dom.bannerRegion.replaceChildren(box);
  }

  function extractApiError(response, payload) {
    let message = `Request failed with status ${response.status}.`;
    let details = [];

    if (payload && typeof payload === "object") {
      if (typeof payload.detail === "string" && payload.detail.trim()) {
        message = payload.detail;
      } else if (Array.isArray(payload.detail)) {
        details = payload.detail.map(normalizeErrorItem);
        message = "The submitted data did not pass validation.";
      }
      if (Array.isArray(payload.errors)) {
        details = payload.errors.map(normalizeErrorItem).filter(Boolean);
      }
    }
    return { message, details: details.filter(Boolean) };
  }

  function normalizeErrorItem(item) {
    if (!item) return "";
    if (typeof item === "string") return item;
    if (typeof item === "object") {
      const location = item.loc === undefined ? "" : safeText(item.loc);
      const message = safeText(item.msg || item.message || "");
      if (location && message) return `${location}: ${message}`;
      return location || message || "Invalid value";
    }
    return String(item);
  }

  async function fetchJson(url, options = {}) {
    const headers = Object.assign(
      { Accept: "application/json" },
      options.headers || {}
    );
    let response;
    try {
      response = await fetch(url, Object.assign({}, options, { headers }));
    } catch (_cause) {
      throw new RequestError(
        "Unable to reach the Tribunal service. Check that the backend is running and try again."
      );
    }

    const raw = await response.text();
    let payload = null;
    if (raw) {
      try {
        payload = JSON.parse(raw);
      } catch (_error) {
        payload = null;
      }
    }

    if (!response.ok) {
      const info = extractApiError(response, payload);
      throw new RequestError(info.message, {
        status: response.status,
        details: info.details,
      });
    }
    if (payload === null) {
      throw new RequestError("The server returned an unreadable response.", {
        status: response.status,
      });
    }
    return payload;
  }

  function showRequestError(title, error, recovery, actions = null) {
    const detailItems =
      error instanceof RequestError ? error.details : [];
    const paragraphs = [];
    if (error instanceof RequestError) {
      paragraphs.push(error.message);
    } else {
      paragraphs.push("An unexpected error occurred while handling the request.");
    }
    if (recovery) paragraphs.push(recovery);

    showBanner("error", title, {
      paragraphs,
      items: detailItems,
      actions: actions || [{ label: "Retry", onClick: initialize }],
    });
  }

  async function initialize() {
    clearBanner();
    state.cases = [];
    state.originalCase = null;
    state.currentCase = null;
    state.editing = false;
    state.activeRun = null;
    state.runFactMap = new Map();
    state.executionMode = null;
    state.executionModeIssue = null;
    state.tribunalConfig = null;
    state.selectedVersion = "version_1";
    dom.versionOptions.replaceChildren(
      el("p", { className: "muted", text: "Loading Tribunal versions…" })
    );
    dom.versionModels.replaceChildren();
    dom.caseSelect.disabled = true;
    dom.caseSelect.replaceChildren(
      el("option", { text: "Loading cases…", attrs: { value: "" } })
    );
    dom.resultsSection.hidden = true;
    dom.runLoading.hidden = true;
    updateModeDisplay();
    dom.chargeContent.replaceChildren(
      el("p", { className: "muted", text: "Loading the case record…" })
    );
    dom.chargeMeta.textContent = "";
    updateControls();

    let healthResult = { available: false, value: null };
    try {
      const health = await fetchJson("/health");
      healthResult = {
        available: true,
        value: health && health.execution_mode,
      };
    } catch (_error) {
      healthResult = { available: false, value: null };
    }

    let configResult = { available: false, value: null };
    let versionError = null;
    try {
      const tribunalConfig = await fetchJson("/api/tribunal-config");
      if (
        !tribunalConfig ||
        !Array.isArray(tribunalConfig.versions) ||
        !tribunalConfig.versions.length
      ) {
        throw new RequestError("The server returned no Tribunal versions.");
      }
      configResult = {
        available: true,
        value: tribunalConfig.execution_mode,
      };
      state.tribunalConfig = tribunalConfig;
      const allowed = tribunalConfig.versions.map((item) => item.version);
      state.selectedVersion = allowed.includes(tribunalConfig.default_version)
        ? tribunalConfig.default_version
        : allowed[0];
    } catch (error) {
      versionError = error;
    }
    const resolvedMode = resolveExecutionMode(healthResult, configResult);
    state.executionMode = resolvedMode.mode;
    state.executionModeIssue = resolvedMode.issue;
    renderVersionDisplay();
    updateModeDisplay();

    try {
      const cases = await fetchJson("/api/cases");
      if (!Array.isArray(cases) || cases.length === 0) {
        throw new RequestError(
          "No case assets are available. Check the server's asset configuration."
        );
      }
      state.cases = cases;
      dom.caseSelect.replaceChildren();
      for (const caseSummary of cases) {
        dom.caseSelect.append(
          el("option", {
            text: `${caseSummary.case_id} — ${caseSummary.title}`,
            attrs: { value: caseSummary.case_id },
          })
        );
      }
      dom.caseSelect.value = cases[0].case_id;
      if (state.executionModeIssue) {
        showBanner("warning", "Execution mode unavailable", {
          paragraphs: [executionModeIssueMessage(state.executionModeIssue)],
          actions: [{ label: "Retry", onClick: initialize }],
        });
      } else if (versionError) {
        showBanner("warning", "Tribunal configuration unavailable", {
          paragraphs: [versionError.message],
          actions: [{ label: "Retry configuration", onClick: initialize }],
        });
      }
      await loadCase(cases[0].case_id);
    } catch (error) {
      renderChargeUnavailable(error);
      updateControls();
      showRequestError(
        "The Tribunal could not load the case",
        error,
        "Check that the backend is running and that the configured case assets are valid, then retry."
      );
    }
  }

  function versionDefinition(version) {
    if (!state.tribunalConfig || !Array.isArray(state.tribunalConfig.versions)) {
      return null;
    }
    return (
      state.tribunalConfig.versions.find((item) => item.version === version) ||
      null
    );
  }

  function versionLabel(version) {
    const definition = versionDefinition(version);
    return definition && definition.label
      ? safeText(definition.label)
      : safeText(version || "Unknown");
  }

  function renderVersionDisplay() {
    clearNode(dom.versionOptions);
    clearNode(dom.versionModels);
    if (!state.tribunalConfig) {
      dom.versionOptions.append(
        el("p", {
          className: "muted",
          text: "Version choices are unavailable because the server configuration could not be loaded.",
        })
      );
      return;
    }
    const versions = state.tribunalConfig.versions;
    for (const definition of versions) {
      const inputId = `version-${safeText(definition.version)}`;
      const input = el("input", {
        attrs: {
          type: "radio",
          name: "tribunal-version",
          id: inputId,
          value: definition.version,
        },
      });
      input.checked = definition.version === state.selectedVersion;
      input.addEventListener("change", () => {
        if (input.checked) {
          state.selectedVersion = definition.version;
          renderVersionDisplay();
        }
      });
      const label = el(
        "label",
        { className: "version-option", attrs: { for: inputId } },
        input,
        el(
          "span",
          { className: "version-option-copy" },
          el("strong", { text: safeText(definition.label) }),
          el("span", {
            className: "version-option-description",
            text: safeText(definition.description),
          })
        )
      );
      dom.versionOptions.append(label);
    }
    renderSelectedVersionModels();
  }

  function renderSelectedVersionModels() {
    clearNode(dom.versionModels);
    const definition = versionDefinition(state.selectedVersion);
    if (!definition || !definition.model_assignments) {
      return;
    }
    dom.versionModels.append(
      el("h3", {
        className: "version-models-title",
        text: `Selected version: ${versionLabel(state.selectedVersion)} — configured model assignments`,
      })
    );
    const list = el("dl", { className: "version-model-list" });
    for (const [agentId, model] of Object.entries(definition.model_assignments)) {
      list.append(
        el("dt", { text: safeText(agentId) }),
        el("dd", { text: safeText(model) })
      );
    }
    dom.versionModels.append(list);
  }

  function updateModeDisplay() {
    const mode = normalizeExecutionMode(state.executionMode);
    if (!mode) {
      if (dom.liveAccessTokenBox) {
        dom.liveAccessTokenBox.hidden = true;
      }
      if (state.executionModeIssue) {
        dom.modeBadge.hidden = false;
        dom.modeBadge.textContent = "Execution mode: unknown";
        dom.modeNote.hidden = false;
        dom.modeNote.textContent = executionModeIssueMessage(
          state.executionModeIssue
        );
      } else {
        dom.modeBadge.hidden = true;
        dom.modeNote.hidden = true;
        dom.modeNote.textContent = "";
      }
      return;
    }
    dom.modeBadge.hidden = false;
    dom.modeBadge.textContent = `Execution mode: ${mode}`;
    if (mode === "mock") {
      dom.modeNote.hidden = false;
      dom.modeNote.textContent =
        "Mock mode is active. The seven agents return deterministic test fixtures, not genuine AI judgments. Every result is labeled accordingly.";
    } else {
      dom.modeNote.hidden = false;
      dom.modeNote.textContent =
        "Live OpenRouter mode is active. Outputs come from the configured model; failed requests are shown as failures, never replaced by mock fixtures.";
    }
    if (dom.liveAccessTokenBox) {
      dom.liveAccessTokenBox.hidden = mode !== "live";
    }
  }

  function liveAccessTokenHeader() {
    if (normalizeExecutionMode(state.executionMode) !== "live") return {};
    if (!state.liveAccessToken) return null;
    return { "X-Tribunal-Live-Access": state.liveAccessToken };
  }

  function updateChargeMeta() {
    if (!state.currentCase) {
      dom.chargeMeta.textContent = "";
      return;
    }
    dom.chargeMeta.textContent =
      `Case ${safeText(state.currentCase.case_id)} · Version ${safeText(
        state.currentCase.version
      )}`;
  }

  function updateControls() {
    const hasCase = Boolean(state.currentCase);
    const locked = state.busy || state.caseLoading;

    dom.editChargeButton.disabled = locked || !hasCase;
    dom.editChargeButton.textContent = state.editing
      ? "Finish editing"
      : "Edit charge sheet";
    dom.editChargeButton.setAttribute("aria-pressed", String(state.editing));

    const mode = normalizeExecutionMode(state.executionMode);
    dom.resetChargeButton.disabled = locked || !hasCase;
    dom.conveneButton.disabled = locked || !hasCase || !mode;
    dom.conveneButton.textContent = state.busy
      ? "Convening the Tribunal…"
      : "Convene the Tribunal";
    dom.caseSelect.disabled = locked || state.cases.length === 0;
    dom.historyButton.disabled = locked;
    if (dom.versionOptions) {
      for (const input of dom.versionOptions.querySelectorAll("input")) {
        input.disabled = locked || !state.tribunalConfig;
      }
    }

    if (!hasCase) {
      dom.conveneHint.textContent = "Preparing the case record…";
    } else if (state.busy) {
      dom.conveneHint.textContent = "Running the seven-agent workflow…";
    } else if (!mode) {
      dom.conveneHint.textContent =
        "Execution mode unavailable: runs are disabled until a supported mode is confirmed.";
    } else if (mode === "mock") {
      dom.conveneHint.textContent =
        "Mock mode runs all seven agents with deterministic fixtures.";
    } else {
      dom.conveneHint.textContent =
        "Live OpenRouter mode runs all seven agents with the configured models.";
    }
  }

  async function loadCase(caseId) {
    state.caseLoading = true;
    updateControls();
    dom.chargeContent.replaceChildren(
      el("p", { className: "muted", text: "Loading the case record…" })
    );
    clearBanner();
    try {
      const caseData = await fetchJson(
        `/api/cases/${encodeURIComponent(caseId)}`
      );
      state.originalCase = cloneData(caseData);
      state.currentCase = cloneData(caseData);
      state.editing = false;
      state.activeRun = null;
      state.runFactMap = new Map();
      dom.resultsSection.hidden = true;
      dom.chargeContent.replaceChildren();
      renderCharge();
      updateChargeMeta();
    } catch (error) {
      state.originalCase = null;
      state.currentCase = null;
      state.editing = false;
      renderChargeUnavailable(error);
      showRequestError(
        "The case record could not be loaded",
        error,
        "Verify that the case assets exist and are valid, then retry.",
        [
          {
            label: "Retry case load",
            onClick: () => loadCase(caseId),
          },
        ]
      );
    } finally {
      state.caseLoading = false;
      updateControls();
    }
  }

  function renderChargeUnavailable(error) {
    dom.chargeMeta.textContent = "";
    const messages = [];
    if (error instanceof RequestError) {
      messages.push(error.message);
      if (error.details.length) messages.push(...error.details);
    } else {
      messages.push("The case record is unavailable.");
    }
    const box = el("div", { className: "empty-state" });
    box.append(
      el("h3", { text: "Case record unavailable" }),
      el("p", { text: messages[0] || "The case record could not be loaded." })
    );
    for (const message of messages.slice(1)) {
      box.append(el("p", { className: "fine-print", text: message }));
    }
    box.append(
      el("p", {
        text: "Check that the backend is running with valid case assets, then try again.",
      }),
      el("button", {
        className: "button button--ghost",
        text: "Retry loading",
        attrs: { type: "button" },
        on: { click: initialize },
      })
    );
    dom.chargeContent.replaceChildren(box);
  }

  function renderCharge() {
    clearNode(dom.chargeContent);
    if (!state.currentCase) return;
    if (state.editing) {
      dom.chargeContent.append(renderEditForm());
    } else {
      dom.chargeContent.append(renderChargeDocument(state.currentCase, false));
    }
  }

  function renderChargeDocument(charge, interactiveFacts) {
    const container = el("div", { className: "charge-document" });
    const facts = Array.isArray(charge.agreed_factual_record)
      ? charge.agreed_factual_record
      : [];
    const questions = Array.isArray(charge.open_questions)
      ? charge.open_questions
      : [];
    const evidenceRules = Array.isArray(charge.evidence_rules)
      ? charge.evidence_rules
      : [];
    const allowedVerdicts = Array.isArray(charge.allowed_verdicts)
      ? charge.allowed_verdicts
      : [];
    const exclusions =
      charge.not_allowed_as_evidence &&
      typeof charge.not_allowed_as_evidence === "object"
        ? charge.not_allowed_as_evidence
        : {};

    container.append(
      el("h3", { className: "charge-title", text: safeText(charge.title) })
    );

    const metaGrid = el("div", { className: "charge-summary-grid" });
    metaGrid.append(
      metaItem("Case ID", charge.case_id),
      metaItem("Version", charge.version),
      metaItem("Defendant", charge.defendant),
      metaItem("Deceased", charge.deceased),
      metaItem("Source", charge.source)
    );
    container.append(metaGrid);

    container.append(
      callout("Act under consideration", charge.act),
      callout("Central question", charge.question)
    );

    const judgmentBlock = el("div", { className: "charge-summary-grid" });
    judgmentBlock.append(
      metaItem("Type of judgment", charge.judgment_type),
      el(
        "div",
        { className: "meta-item" },
        el("span", { className: "meta-label", text: "Allowed verdicts" }),
        el(
          "div",
          { className: "verdict-options" },
          ...allowedVerdicts.map((verdict) =>
            el("span", { className: "verdict-chip", text: safeText(verdict) })
          )
        )
      )
    );
    container.append(judgmentBlock);

    const factsDetails = el(
      "details",
      { attrs: { open: true } },
      el("summary", {
        text: `Agreed factual record (${facts.length} facts)`,
      })
    );
    const factList = el("ol", { className: "fact-list" });
    for (const fact of facts) {
      const id = safeText(fact.fact_id);
      const idNode = interactiveFacts
        ? el("button", {
            className: "fact-ref",
            text: id,
            attrs: {
              type: "button",
              "aria-label": `Show charge-sheet fact ${id} from this run's snapshot`,
            },
            on: { click: () => openFactDialog(id) },
          })
        : el("span", { className: "fact-id", text: id });
      factList.append(
        el(
          "li",
          { className: "fact-item" },
          idNode,
          el("div", { className: "fact-text", text: safeText(fact.text) })
        )
      );
    }
    factsDetails.append(factList);
    container.append(factsDetails);

    const questionsDetails = el(
      "details",
      { attrs: { open: true } },
      el("summary", {
        text: `Open questions (${questions.length})`,
      })
    );
    const questionGrid = el("div", { className: "question-grid" });
    for (const question of questions) {
      questionGrid.append(
        el(
          "article",
          { className: "question-item" },
          el(
            "div",
            { className: "question-heading" },
            el("span", {
              className: "question-label",
              text: safeText(question.label),
            })
          ),
          el("p", {
            className: "question-text",
            text: safeText(question.text),
          })
        )
      );
    }
    questionsDetails.append(questionGrid);
    container.append(questionsDetails);

    const evidenceDetails = el(
      "details",
      { attrs: { open: true } },
      el("summary", { text: "Evidence rules and restrictions" })
    );
    const ruleList = el("ul", { className: "rule-list" });
    for (const rule of evidenceRules) {
      ruleList.append(el("li", { text: safeText(rule) }));
    }
    evidenceDetails.append(ruleList);
    evidenceDetails.append(
      el(
        "div",
        { className: "notice-box" },
        el("strong", { text: "Not allowed as evidence: " }),
        document.createTextNode(safeText(exclusions.rule)),
        el("br"),
        el("strong", { text: "Official exercise-leader exception: " }),
        document.createTextNode(safeText(exclusions.official_exception)),
        el("br"),
        el("strong", { text: "Override mechanism implemented: " }),
        document.createTextNode(
          exclusions.override_mechanism_implemented === false
            ? "No — documentation only."
            : "No."
        )
      )
    );
    container.append(evidenceDetails);

    const noteDetails = el(
      "details",
      {},
      el("summary", { text: "Note to judges" })
    );
    noteDetails.append(
      el("p", {
        className: "reasoning-text",
        text: safeText(charge.note_to_judges),
      })
    );
    container.append(noteDetails);

    return container;
  }

  function metaItem(label, value) {
    return el(
      "div",
      { className: "meta-item" },
      el("span", { className: "meta-label", text: label }),
      el("span", { className: "meta-value", text: safeText(value) })
    );
  }

  function callout(label, value) {
    return el(
      "div",
      { className: "callout" },
      el("span", { className: "callout-label", text: label }),
      el("p", { className: "callout-text", text: safeText(value) })
    );
  }

  function nextFieldId(prefix) {
    fieldCounter += 1;
    return `${prefix}-${fieldCounter}`;
  }

  function makeField(labelText, value, onInput, options = {}) {
    const id = nextFieldId("charge-field");
    const control = options.multiline
      ? el("textarea", {
          className: "textarea-control",
          attrs: { id, rows: options.rows || 3 },
        })
      : el("input", {
          className: "input-control",
          attrs: { id, type: "text" },
        });
    control.value = safeText(value);
    control.addEventListener("input", () => onInput(control.value));
    const wrapper = el("div", {
      className: `form-field${options.wide ? " form-field--wide" : ""}`,
    });
    wrapper.append(
      el("label", {
        className: "control-label",
        attrs: { for: id },
        text: labelText,
      }),
      control
    );
    if (options.help) {
      wrapper.append(el("p", { className: "form-help", text: options.help }));
    }
    return wrapper;
  }

  function renderEditForm() {
    const charge = state.currentCase;
    const form = el("form", {
      className: "charge-form",
      attrs: { novalidate: true },
      on: {
        submit: (event) => {
          event.preventDefault();
        },
      },
    });

    form.append(
      el("p", {
        className: "fine-print",
        text: "Edit the charge sheet for this submission. Case ID, version, fact IDs and allowed verdicts remain fixed for traceability. Changes take effect when you convene the Tribunal.",
      })
    );

    const mainGrid = el("div", { className: "form-grid" });
    mainGrid.append(
      makeField("Case title", charge.title, (value) => {
        charge.title = value;
      }),
      makeField(
        "Source",
        charge.source,
        (value) => {
          charge.source = value;
        },
        { wide: true }
      ),
      makeField("Defendant", charge.defendant, (value) => {
        charge.defendant = value;
      }),
      makeField("Deceased", charge.deceased, (value) => {
        charge.deceased = value;
      }),
      makeField(
        "Act under consideration",
        charge.act,
        (value) => {
          charge.act = value;
        },
        { multiline: true, rows: 3, wide: true }
      ),
      makeField(
        "Central question",
        charge.question,
        (value) => {
          charge.question = value;
        },
        { multiline: true, rows: 3, wide: true }
      ),
      makeField(
        "Type of judgment",
        charge.judgment_type,
        (value) => {
          charge.judgment_type = value;
        },
        { multiline: true, rows: 2, wide: true }
      )
    );
    form.append(mainGrid);

    const factsFieldset = el(
      "fieldset",
      {},
      el("legend", { text: "Agreed factual record" }),
      el("p", {
        className: "form-help",
        text: "Fact IDs are fixed so evidence references in arguments remain traceable.",
      })
    );
    const facts = Array.isArray(charge.agreed_factual_record)
      ? charge.agreed_factual_record
      : [];
    facts.forEach((fact, index) => {
      const controlId = nextFieldId("fact-text");
      const textarea = el("textarea", {
        className: "textarea-control",
        attrs: { id: controlId, rows: 2 },
      });
      textarea.value = safeText(fact.text);
      textarea.addEventListener("input", () => {
        charge.agreed_factual_record[index].text = textarea.value;
      });
      factsFieldset.append(
        el(
          "div",
          { className: "fact-edit-row" },
          el("label", {
            className: "fact-id",
            attrs: { for: controlId },
            text: safeText(fact.fact_id),
          }),
          textarea
        )
      );
    });
    form.append(factsFieldset);

    const questionsFieldset = el(
      "fieldset",
      {},
      el("legend", { text: "Open questions" })
    );
    const questions = Array.isArray(charge.open_questions)
      ? charge.open_questions
      : [];
    questions.forEach((question, index) => {
      const row = el("div", { className: "question-edit-row" });
      row.append(
        makeField("Question label", question.label, (value) => {
          charge.open_questions[index].label = value;
        }),
        makeField(
          "Question text",
          question.text,
          (value) => {
            charge.open_questions[index].text = value;
          },
          { multiline: true, rows: 2 }
        )
      );
      questionsFieldset.append(row);
    });
    form.append(questionsFieldset);

    const rulesFieldset = el(
      "fieldset",
      {},
      el("legend", { text: "Evidence rules" })
    );
    const rules = Array.isArray(charge.evidence_rules)
      ? charge.evidence_rules
      : [];
    rules.forEach((rule, index) => {
      rulesFieldset.append(
        el(
          "div",
          { className: "rule-edit-row" },
          makeField(
            `Evidence rule ${index + 1}`,
            rule,
            (value) => {
              charge.evidence_rules[index] = value;
            },
            { multiline: true, rows: 2 }
          )
        )
      );
    });
    form.append(rulesFieldset);

    const exclusions = charge.not_allowed_as_evidence || {};
    const exclusionsFieldset = el(
      "fieldset",
      {},
      el("legend", { text: "Evidence restrictions" }),
      makeField(
        "Not allowed as evidence",
        exclusions.rule,
        (value) => {
          charge.not_allowed_as_evidence.rule = value;
        },
        { multiline: true, rows: 2, wide: true }
      ),
      makeField(
        "Official exercise-leader exception (documentation only)",
        exclusions.official_exception,
        (value) => {
          charge.not_allowed_as_evidence.official_exception = value;
        },
        { multiline: true, rows: 2, wide: true }
      ),
      el("p", {
        className: "form-fixed",
        text: "Override mechanism implemented: No — documentation only.",
      })
    );
    form.append(exclusionsFieldset);

    form.append(
      makeField(
        "Note to judges",
        charge.note_to_judges,
        (value) => {
          charge.note_to_judges = value;
        },
        { multiline: true, rows: 2, wide: true }
      )
    );

    form.append(
      el("p", {
        className: "fine-print",
        text: "Use Reset to original to restore the case record loaded from the server.",
      })
    );

    return form;
  }

  function setBusy(busy) {
    state.busy = busy;
    updateControls();
  }

  async function handleConvene() {
    if (state.busy || state.caseLoading || !state.currentCase) return;
    const mode = normalizeExecutionMode(state.executionMode);
    if (!mode) {
      showBanner("warning", "Execution mode unavailable", {
        paragraphs: [
          executionModeIssueMessage(state.executionModeIssue || "unavailable"),
        ],
        actions: [{ label: "Retry", onClick: initialize }],
      });
      return;
    }
    if (mode === "live" && !state.liveAccessToken) {
      showBanner("warning", "Live access token required", {
        paragraphs: [
          "Live mode requires an access token. Enter the token in the live access token field above, then try again.",
        ],
        actions: [
          {
            label: "Enter access token",
            onClick: () => dom.liveAccessTokenInput && dom.liveAccessTokenInput.focus(),
          },
          { label: "Try again", onClick: handleConvene },
        ],
      });
      return;
    }
    clearBanner();
    setBusy(true);
    dom.resultsSection.hidden = true;
    dom.loadingModeNote.textContent =
      (mode === "mock"
        ? "Mock mode is active: outputs will be deterministic test fixtures, not genuine AI judgments. "
        : "Live OpenRouter mode is active: outputs come from the configured models; failed requests are shown as failures. ") +
      `Selected version: ${versionLabel(state.selectedVersion)}.`;
    dom.runLoading.hidden = false;
    scrollToElement(dom.runLoading);

    try {
      const run = await fetchJson("/api/runs", {
        method: "POST",
        headers: Object.assign(
          { "Content-Type": "application/json" },
          liveAccessTokenHeader() || {}
        ),
        body: JSON.stringify({
          version: state.selectedVersion,
          charge_sheet: state.currentCase,
        }),
      });
      if (!run || typeof run !== "object") {
        throw new RequestError("The server returned an invalid run record.");
      }
      dom.reflectionInput.value = "";
      renderRun(run);
      dom.resultsSection.hidden = false;
      scrollToElement(dom.resultsSection);
    } catch (error) {
      dom.resultsSection.hidden = true;
      const actions = [
        {
          label: "Try again",
          onClick: handleConvene,
        },
        {
          label: "Review charge sheet",
          onClick: () => {
            state.editing = true;
            renderCharge();
            updateControls();
            scrollToElement(dom.chargeContent);
          },
        },
      ];
      showRequestError(
        "The Tribunal could not complete this run",
        error,
        "Review the charge sheet and try again. If the problem persists, verify that the backend and case assets are configured correctly.",
        actions
      );
      scrollToElement(dom.bannerRegion);
    } finally {
      dom.runLoading.hidden = true;
      setBusy(false);
    }
  }

  function statusInfo(status) {
    const value = safeText(status || "unknown");
    switch (value) {
      case "completed":
        return {
          label: "Completed",
          className: "completed",
          description:
            "All four advocates and all three judges returned validated outputs. The three verdicts remain independent.",
        };
      case "failed":
        return {
          label: "Failed",
          className: "failed",
          description:
            "An advocate did not return a validated argument. Judges were not convened. Successful advocate outputs, if any, are preserved below.",
        };
      case "incomplete":
        return {
          label: "Incomplete",
          className: "incomplete",
          description:
            "One or more judges did not return a valid verdict. Successful verdicts remain separate and each judge failure is shown explicitly.",
        };
      case "running":
        return {
          label: "Running",
          className: "running",
          description:
            "This run is still marked as running. Outputs may not be available yet.",
        };
      default:
        return {
          label: value,
          className: "running",
          description: "The run status could not be interpreted.",
        };
    }
  }

  function statusPill(status) {
    const info = statusInfo(status);
    return el("span", {
      className: `status-pill status-pill--${info.className}`,
      text: info.label,
    });
  }

  function renderRun(run) {
    state.activeRun = run;
    state.runFactMap = new Map();
    const facts =
      run.charge_sheet && Array.isArray(run.charge_sheet.agreed_factual_record)
        ? run.charge_sheet.agreed_factual_record
        : [];
    for (const fact of facts) {
      if (fact && fact.fact_id !== undefined) {
        state.runFactMap.set(safeText(fact.fact_id), safeText(fact.text));
      }
    }

    renderRunSummary(run);
    renderRunSnapshot(run);
    renderAdvocates(run);
    renderJudges(run);

    const info = statusInfo(run.status);
    if (run.status === "failed") {
      showBanner("error", "Run failed — judging did not proceed", {
        paragraphs: [info.description],
      });
    } else if (run.status === "incomplete") {
      showBanner("warning", "Run incomplete — judge stage has a failure", {
        paragraphs: [info.description],
      });
    } else if (run.status === "running") {
      showBanner("warning", "Run still in progress", {
        paragraphs: [info.description],
      });
    } else {
      clearBanner();
    }
  }

  function configuredModelText(run) {
    if (run && run.model_assignments) {
      const models = Object.values(run.model_assignments);
      const distinct = Array.from(new Set(models));
      if (distinct.length === 1) return safeText(distinct[0]);
      if (distinct.length > 1) return `${distinct.length} configured models`;
    }
    if (!run || !run.model_configuration) {
      return "Not configured";
    }
    const model = run.model_configuration.model;
    return typeof model === "string" && model ? safeText(model) : "Not configured";
  }

  function returnedModelText(run) {
    if (!run || !run.observability || typeof run.observability !== "object") {
      return "Unknown";
    }
    const actualModels = [];
    let missing = 0;
    for (const agentId of Object.keys(run.observability)) {
      const observation = run.observability[agentId];
      if (observation && observation.actual_model) {
        if (!actualModels.includes(observation.actual_model)) {
          actualModels.push(observation.actual_model);
        }
      } else {
        missing += 1;
      }
    }
    if (actualModels.length && missing) {
      return `${actualModels.length} distinct reported; ${missing} unknown`;
    }
    if (actualModels.length === 1) return safeText(actualModels[0]);
    if (actualModels.length > 1) {
      return `${actualModels.length} distinct reported models`;
    }
    return run.execution_mode === "mock"
      ? "Not reported (mock execution)"
      : "Unknown (not reported by provider)";
  }

  function observationForAgent(run, agentId) {
    if (!run || !run.observability || typeof run.observability !== "object") {
      return null;
    }
    const observation = run.observability[agentId];
    return observation && typeof observation === "object" ? observation : null;
  }

  function modelInfoBlock(run, agentId) {
    const configured =
      run && run.model_assignments && typeof run.model_assignments === "object"
        ? run.model_assignments[agentId]
        : null;
    const observation = observationForAgent(run, agentId);
    const requested =
      observation && observation.requested_model
        ? observation.requested_model
        : configured;
    let actualText;
    if (observation && observation.actual_model) {
      actualText = safeText(observation.actual_model);
    } else if (run && run.execution_mode === "mock") {
      actualText = "Not reported (mock execution — not a genuine model call)";
    } else {
      actualText = "Unknown (provider did not report an actual model)";
    }
    const block = el("div", { className: "agent-model-info" });
    block.append(
      el("p", {
        className: "agent-model-line",
        text: `Configured: ${configured ? safeText(configured) : "Not recorded"}`,
      }),
      el("p", {
        className: "agent-model-line",
        text: `Requested: ${requested ? safeText(requested) : "Not recorded"}`,
      }),
      el("p", {
        className: "agent-model-line",
        text: `Actual: ${actualText}`,
      })
    );
    if (observation && observation.model_mismatch === true) {
      block.append(
        el("p", {
          className: "agent-model-warning",
          text: "Model mismatch: the provider reported a different actual model than requested.",
        })
      );
    }
    return block;
  }

  function renderRunModelSection(run) {
    const container = el("div", { className: "run-model-section" });
    container.append(
      el("h4", {
        className: "card-section-title",
        text: `Version and model assignments — ${versionLabel(run.version)}`,
      })
    );
    const assignments =
      run.model_assignments && typeof run.model_assignments === "object"
        ? run.model_assignments
        : {};
    const list = el("dl", { className: "version-model-list run-model-list" });
    const agentIds = [
      ...(Array.isArray(run.advocates) ? run.advocates : []),
      ...(Array.isArray(run.judges) ? run.judges : []),
    ].map((agent) => agent.agent_id);
    const ids = agentIds.length ? agentIds : Object.keys(assignments);
    for (const agentId of ids) {
      const observation = observationForAgent(run, agentId);
      const actual =
        observation && observation.actual_model
          ? safeText(observation.actual_model)
          : run.execution_mode === "mock"
          ? "unknown (mock)"
          : "unknown";
      const requested =
        observation && observation.requested_model
          ? observation.requested_model
          : assignments[agentId];
      list.append(
        el("dt", { text: safeText(agentId) }),
        el("dd", {
          text: `configured ${safeText(
            assignments[agentId] || "not recorded"
          )} · requested ${safeText(requested || "not recorded")} · actual ${actual}`,
        })
      );
    }
    container.append(list);

    const diversity = run.model_diversity;
    if (diversity && typeof diversity === "object") {
      const lines = [
        `Configured diversity: ${safeText(
          diversity.configured_distinct_model_count
        )} distinct model(s); all seven distinct: ${
          diversity.configured_all_distinct ? "yes" : "no"
        }.`,
      ];
      if (
        Array.isArray(diversity.actual_metadata_missing_agents) &&
        diversity.actual_metadata_missing_agents.length
      ) {
        lines.push(
          `Actual model metadata missing for: ${safeText(
            diversity.actual_metadata_missing_agents.join(", ")
          )}. Verified actual diversity remains unknown for those participants.`
        );
      }
      if (diversity.actual_all_distinct === true) {
        lines.push(
          `Verified actual diversity: ${safeText(
            diversity.actual_distinct_model_count
          )} distinct reported models; all seven are distinct.`
        );
      } else if (diversity.actual_all_distinct === false) {
        lines.push(
          `Verified actual diversity: not all seven reported models are distinct (${safeText(
            diversity.actual_distinct_model_count
          )} distinct reported).`
        );
      } else {
        lines.push(
          "Verified actual diversity: unknown until actual model metadata is reported for all seven participants."
        );
      }
      if (
        Array.isArray(diversity.actual_model_mismatches) &&
        diversity.actual_model_mismatches.length
      ) {
        lines.push(
          `Actual model mismatches: ${safeText(
            diversity.actual_model_mismatches.join(", ")
          )}.`
        );
      }
      for (const line of lines) {
        container.append(el("p", { className: "fine-print", text: line }));
      }
    }
    return container;
  }

  function renderRunSummary(run) {
    clearNode(dom.runSummary);
    const info = statusInfo(run.status);
    const chargeTitle =
      run.charge_sheet && run.charge_sheet.title
        ? run.charge_sheet.title
        : `Case ${safeText(run.case_id)}`;

    const top = el(
      "div",
      { className: "run-summary-top" },
      el(
        "div",
        {},
        el("h3", { className: "run-title", text: safeText(chargeTitle) }),
        el("p", {
          className: "section-meta",
          text: `Case ${safeText(run.case_id)} · Run ${safeText(run.run_id)}`,
        })
      ),
      statusPill(run.status)
    );
    dom.runSummary.append(top);

    const metaGrid = el("div", { className: "run-meta" });
    metaGrid.append(
      metaItem("Case ID", run.case_id),
      metaItem("Run ID", run.run_id),
      metaItem("Tribunal version", versionLabel(run.version)),
      metaItem(
        "Execution mode",
        run.execution_mode === "mock"
          ? "mock (deterministic fixture)"
          : run.execution_mode
      ),
      metaItem("Started", formatTimestamp(run.created_at)),
      metaItem(
        "Completed",
        run.completed_at ? formatTimestamp(run.completed_at) : "Not completed"
      ),
      metaItem(
        "Configured model",
        configuredModelText(run)
      ),
      metaItem(
        "Returned model",
        returnedModelText(run)
      )
    );
    dom.runSummary.append(metaGrid);
    dom.runSummary.append(renderRunModelSection(run));

    dom.runSummary.append(
      el("p", { className: "fine-print", text: info.description })
    );
    if (run.execution_mode === "mock") {
      dom.runSummary.append(
        el("p", {
          className: "fine-print",
          text: "Mock execution: every output in this record is a deterministic test fixture, not a genuine AI judgment.",
        })
      );
    }
  }

  function renderRunSnapshot(run) {
    clearNode(dom.runSnapshotContent);
    dom.runSnapshotDetails.open = false;
    if (!run.charge_sheet || typeof run.charge_sheet !== "object") {
      dom.runSnapshotContent.append(
        el("p", {
          className: "muted",
          text: "No charge-sheet snapshot is available for this run.",
        })
      );
      return;
    }
    dom.runSnapshotContent.append(
      el("p", {
        className: "fine-print",
        text: "This is the exact charge sheet submitted for this run. Fact references throughout the results resolve against this snapshot, not the editor.",
      }),
      renderChargeDocument(run.charge_sheet, true)
    );
  }

  function factRefButton(factId) {
    return el("button", {
      className: "fact-ref",
      text: factId,
      attrs: {
        type: "button",
        "aria-label": `Show charge-sheet fact ${factId} from this run's snapshot`,
      },
      on: { click: () => openFactDialog(factId) },
    });
  }

  function renderAdvocates(run) {
    clearNode(dom.advocatesContent);
    const agents = Array.isArray(run.advocates) ? run.advocates : [];
    const groups = {
      defense: [],
      prosecution: [],
      other: [],
    };
    for (const agent of agents) {
      if (agent && agent.side === "defense") {
        groups.defense.push(agent);
      } else if (agent && agent.side === "prosecution") {
        groups.prosecution.push(agent);
      } else {
        groups.other.push(agent);
      }
    }

    const definitions = [
      {
        key: "defense",
        title: "Defense",
        agents: groups.defense,
      },
      {
        key: "prosecution",
        title: "Prosecution",
        agents: groups.prosecution,
      },
      {
        key: "other",
        title: "Advocates",
        agents: groups.other,
      },
    ];

    let renderedAny = false;
    for (const definition of definitions) {
      if (!definition.agents.length) continue;
      renderedAny = true;
      const group = el("div", {
        className: `advocate-group advocate-group--${definition.key}`,
      });
      group.append(
        el(
          "div",
          { className: "advocate-group-head" },
          el("h4", {
            className: "advocate-group-title",
            text: definition.title,
          }),
          el("span", {
            className: "advocate-group-count",
            text: "Independent voices",
          })
        )
      );
      const cards = el("div", { className: "advocate-group-cards" });
      for (const agent of definition.agents) {
        cards.append(renderAdvocateCard(agent, definition.key, run));
      }
      group.append(cards);
      dom.advocatesContent.append(group);
    }

    if (!renderedAny) {
      dom.advocatesContent.append(
        el("div", {
          className: "empty-state",
          text: "No advocate records are available for this run.",
        })
      );
    }
  }

  function renderAdvocateCard(agent, sideKey, run) {
    const sideClass =
      sideKey === "defense"
        ? " advocate-card--defense"
        : sideKey === "prosecution"
        ? " advocate-card--prosecution"
        : "";
    const statusClass =
      agent.status === "failed"
        ? " advocate-card--failed"
        : agent.status === "pending" || agent.status === "running"
        ? " advocate-card--pending"
        : "";
    const card = el("article", {
      className: `advocate-card${sideClass}${statusClass}`,
    });

    const name = safeText(agent.name || agent.agent_id);
    const subtitleParts = [];
    if (agent.title) subtitleParts.push(safeText(agent.title));
    if (agent.speaks_for) {
      subtitleParts.push(`Speaks for: ${safeText(agent.speaks_for)}`);
    }
    const headLeft = el(
      "div",
      {},
      el("h4", { className: "agent-name", text: name }),
      subtitleParts.length
        ? el("p", {
            className: "agent-subtitle",
            text: subtitleParts.join(" · "),
          })
        : null
    );
    const headRight = el("div", { className: "agent-head-right" });
    if (sideKey === "defense" || sideKey === "prosecution") {
      headRight.append(
        el("span", {
          className: `side-tag side-tag--${sideKey}`,
          text: sideKey === "defense" ? "Defense" : "Prosecution",
        })
      );
    }
    if (agent.status === "failed") {
      headRight.append(
        el("span", { className: "side-tag side-tag--neutral", text: "Failed" })
      );
    }
    card.append(el("div", { className: "agent-head" }, headLeft, headRight));
    card.append(modelInfoBlock(run, agent.agent_id));

    if (agent.status === "succeeded" && agent.output) {
      const output = agent.output;
      card.append(
        el(
          "div",
          { className: "position-block" },
          el("span", { className: "small-label", text: "Position" }),
          el("p", {
            className: "position-text",
            text: safeText(output.position),
          })
        )
      );

      const argumentSection = el("div", {});
      argumentSection.append(
        el("h5", { className: "card-section-title", text: "Argument" })
      );
      const argumentList = el("ol", { className: "argument-list" });
      const points = Array.isArray(output.argument) ? output.argument : [];
      for (const point of points) {
        const item = el("li", { className: "argument-point" });
        item.append(
          el("span", { text: safeText(point && point.point) })
        );
        const factIds =
          point && Array.isArray(point.fact_ids) ? point.fact_ids : [];
        if (factIds.length) {
          const refRow = el(
            "div",
            { className: "fact-ref-row" },
            el("span", { className: "fact-ref-label", text: "Fact references:" })
          );
          for (const factId of factIds) {
            refRow.append(factRefButton(safeText(factId)));
          }
          item.append(refRow);
        }
        argumentList.append(item);
      }
      argumentSection.append(argumentList);
      card.append(argumentSection);

      const opposing =
        output.strongest_point_against &&
        typeof output.strongest_point_against === "object"
          ? output.strongest_point_against
          : {};
      const opposingDetails = el(
        "details",
        {},
        el("summary", { text: "Strongest opposing point and response" }),
        el(
          "p",
          { className: "reasoning-text" },
          el("strong", { text: "Opposing point: " }),
          document.createTextNode(safeText(opposing.point))
        ),
        el(
          "p",
          { className: "reasoning-text" },
          el("strong", { text: "Response: " }),
          document.createTextNode(safeText(opposing.response))
        )
      );
      card.append(opposingDetails);

      const doubtDetails = el(
        "details",
        {},
        el("summary", { text: "Doubt" }),
        el("p", {
          className: "reasoning-text",
          text: safeText(output.doubt),
        })
      );
      card.append(doubtDetails);

      const closingDetails = el(
        "details",
        {},
        el("summary", { text: "Closing statement (120 words or fewer)" }),
        el("p", {
          className: "reasoning-text",
          text: safeText(output.closing),
        })
      );
      card.append(closingDetails);
    } else if (agent.status === "failed") {
      card.append(
        el(
          "div",
          { className: "failure-block" },
          el("p", {
            className: "failure-title",
            text: "Failed — no valid argument returned",
          }),
          el("p", {
            className: "failure-detail",
            text: safeText(
              agent.error || "The agent did not return a validated argument."
            ),
          }),
          el("p", {
            className: "fine-print",
            text: "No position, argument or closing is fabricated for a failed execution.",
          })
        )
      );
    } else {
      const label =
        agent.status === "running" ? "Running" : "Not executed";
      card.append(
        el(
          "div",
          { className: "failure-block" },
          el("p", { className: "failure-title", text: label }),
          el("p", {
            className: "failure-detail",
            text: "No validated argument output is available for this advocate.",
          })
        )
      );
    }

    return card;
  }

  function renderJudges(run) {
    clearNode(dom.judgesContent);
    const judges = Array.isArray(run.judges) ? run.judges : [];
    const allPending =
      judges.length > 0 &&
      judges.every((judge) => judge && judge.status === "pending");

    if (allPending && run.status === "failed") {
      dom.judgesContent.append(
        el(
          "div",
          { className: "notice-box judges-barrier" },
          el("strong", { text: "Judges were not convened. " }),
          document.createTextNode(
            "All four advocates must return validated arguments before the judging stage begins. No judge verdict was produced."
          )
        )
      );
    }

    if (!judges.length) {
      dom.judgesContent.append(
        el("div", {
          className: "empty-state judges-barrier",
          text: "No judge records are available for this run.",
        })
      );
      return;
    }

    for (const judge of judges) {
      dom.judgesContent.append(renderJudgeCard(judge, allPending, run));
    }
  }

  function renderJudgeCard(judge, allPending, run) {
    const statusClass =
      judge.status === "failed"
        ? " judge-card--failed"
        : judge.status === "pending" || judge.status === "running"
        ? " judge-card--pending"
        : "";
    const card = el("article", { className: `judge-card${statusClass}` });

    const subtitleParts = [];
    if (judge.title) subtitleParts.push(safeText(judge.title));
    const headLeft = el(
      "div",
      {},
      el("h4", {
        className: "agent-name",
        text: safeText(judge.name || judge.agent_id),
      }),
      subtitleParts.length
        ? el("p", {
            className: "agent-subtitle",
            text: subtitleParts.join(" · "),
          })
        : null,
      judge.based_on
        ? el("p", {
            className: "judge-framework",
            text: `Framework principles: ${safeText(judge.based_on)}`,
          })
        : null
    );
    const headRight = el(
      "span",
      { className: "side-tag side-tag--neutral", text: "Independent" }
    );
    card.append(el("div", { className: "agent-head" }, headLeft, headRight));
    card.append(modelInfoBlock(run, judge.agent_id));

    if (judge.status === "succeeded" && judge.output) {
      const output = judge.output;
      const verdictBlock = el(
        "div",
        { className: "verdict-block" },
        el("span", { className: "small-label", text: "Verdict" }),
        el(
          "p",
          { className: "verdict-value" },
          el("span", {
            className: "verdict-mark",
            text: "§",
            attrs: { "aria-hidden": "true" },
          }),
          el("span", { text: safeText(output.verdict) })
        )
      );
      card.append(verdictBlock);

      const principleSection = el(
        "div",
        { className: "judge-section" },
        el("span", { className: "small-label", text: "Main principle" }),
        el("p", {
          className: "reasoning-text",
          text: safeText(output.main_principle),
        })
      );
      card.append(principleSection);

      const reasonsSection = el(
        "div",
        { className: "judge-section" },
        el("span", { className: "small-label", text: "Reasons" })
      );
      const reasonList = el("ol", { className: "reason-list" });
      const reasons = Array.isArray(output.reasons) ? output.reasons : [];
      for (const reason of reasons) {
        reasonList.append(el("li", { text: safeText(reason) }));
      }
      reasonsSection.append(reasonList);
      card.append(reasonsSection);

      const objection =
        output.strongest_objection &&
        typeof output.strongest_objection === "object"
          ? output.strongest_objection
          : {};
      const objectionSection = el(
        "div",
        { className: "judge-section" },
        el("span", { className: "small-label", text: "Strongest objection" }),
        el("p", {
          className: "reasoning-text",
          text: safeText(objection.objection),
        }),
        el(
          "div",
          { className: "answer-block" },
          el("span", { className: "small-label", text: "Response" }),
          el("p", {
            className: "reasoning-text",
            text: safeText(objection.response),
          })
        )
      );
      card.append(objectionSection);

      const doubtSection = el(
        "div",
        { className: "judge-section" },
        el("span", {
          className: "small-label",
          text: "Doubt that could change the verdict",
        }),
        el("p", {
          className: "reasoning-text",
          text: safeText(output.doubt),
        })
      );
      card.append(doubtSection);
    } else if (judge.status === "failed") {
      card.append(
        el(
          "div",
          { className: "failure-block" },
          el("p", {
            className: "failure-title",
            text: "Judge failed — no valid verdict",
          }),
          el("p", {
            className: "failure-detail",
            text: safeText(
              judge.error || "The judge did not return a validated verdict."
            ),
          }),
          el("p", {
            className: "fine-print",
            text: "This failure is not a verdict and is not counted, ranked or merged with the other judges.",
          })
        )
      );
    } else {
      const label =
        judge.status === "running"
          ? "Running"
          : allPending
          ? "Not convened"
          : "Pending";
      card.append(
        el(
          "div",
          { className: "failure-block" },
          el("p", { className: "failure-title", text: label }),
          el("p", {
            className: "failure-detail",
            text:
              label === "Not convened"
                ? "The advocate stage did not complete validation, so this judge was not executed and no verdict exists."
                : "No validated verdict is available for this judge.",
          })
        )
      );
    }

    return card;
  }

  function openFactDialog(factId) {
    const id = safeText(factId);
    dom.factTitle.textContent = `Charge-sheet fact ${id}`;
    if (state.runFactMap.has(id)) {
      dom.factText.textContent = state.runFactMap.get(id);
      dom.factSource.textContent = state.activeRun
        ? `From the submitted charge-sheet snapshot for run ${state.activeRun.run_id}.`
        : "From the submitted charge-sheet snapshot.";
    } else {
      dom.factText.textContent =
        "This fact ID is not present in the selected run's charge-sheet snapshot.";
      dom.factSource.textContent =
        "No matching fact was found in the run snapshot.";
    }
    if (!dom.factDialog.open) {
      if (typeof dom.factDialog.showModal === "function") {
        dom.factDialog.showModal();
      } else {
        dom.factDialog.setAttribute("open", "");
      }
    }
  }

  function openHistory() {
    clearNode(dom.historyContent);
    dom.historyContent.append(
      el("p", { className: "muted", text: "Loading run history…" })
    );
    if (!dom.historyDialog.open) {
      if (typeof dom.historyDialog.showModal === "function") {
        dom.historyDialog.showModal();
      } else {
        dom.historyDialog.setAttribute("open", "");
      }
    }
    loadHistory();
  }

  function closeHistory() {
    if (dom.historyDialog.open) {
      dom.historyDialog.close();
    } else {
      dom.historyDialog.removeAttribute("open");
    }
  }

  async function loadHistory() {
    clearNode(dom.historyContent);
    dom.historyContent.append(
      el("p", { className: "muted", text: "Loading run history…" })
    );
    try {
      const runs = await fetchJson("/api/runs");
      renderHistoryList(Array.isArray(runs) ? runs : []);
    } catch (error) {
      renderHistoryError(error);
    }
  }

  function renderHistoryList(runs) {
    clearNode(dom.historyContent);
    if (!runs.length) {
      const empty = el("div", { className: "empty-state" });
      empty.append(
        el("h3", { text: "No previous runs" }),
        el("p", {
          text: "No Tribunal runs have been recorded yet. Close this dialog and choose Convene the Tribunal to create the first run.",
        }),
        el("button", {
          className: "button button--ghost",
          text: "Close",
          attrs: { type: "button" },
          on: { click: closeHistory },
        })
      );
      dom.historyContent.append(empty);
      return;
    }

    const list = el("ul", { className: "history-list" });
    for (const run of runs) {
      const chargeTitle =
        run.charge_sheet && run.charge_sheet.title
          ? run.charge_sheet.title
          : `Case ${safeText(run.case_id)}`;
      const button = el("button", {
        className: "history-item-button",
        attrs: { type: "button" },
        on: { click: () => openRunFromHistory(run.run_id) },
      });
      const top = el(
        "div",
        { className: "history-item-top" },
        el("span", { className: "history-item-title", text: chargeTitle }),
        statusPill(run.status)
      );
      const meta = el(
        "div",
        { className: "history-item-meta" },
        document.createTextNode(
          `${formatTimestamp(run.created_at)} · Case ${safeText(
            run.case_id
          )} · ${versionLabel(run.version)} · Mode ${safeText(
            run.execution_mode
          )} · Run ${safeText(run.run_id)}`
        )
      );
      button.append(top, meta);
      list.append(el("li", {}, button));
    }
    dom.historyContent.append(list);
  }

  function renderHistoryError(error) {
    clearNode(dom.historyContent);
    const box = el("div", { className: "empty-state" });
    box.append(
      el("h3", { text: "Run history unavailable" }),
      el("p", {
        text:
          error instanceof RequestError
            ? error.message
            : "The run history could not be loaded.",
      })
    );
    if (error instanceof RequestError && error.details.length) {
      for (const detail of error.details) {
        box.append(el("p", { className: "fine-print", text: detail }));
      }
    }
    box.append(
      el("p", {
        text: "Check that the backend is running and try again.",
      }),
      el("button", {
        className: "button button--ghost",
        text: "Retry",
        attrs: { type: "button" },
        on: { click: loadHistory },
      })
    );
    dom.historyContent.append(box);
  }

  async function openRunFromHistory(runId) {
    clearNode(dom.historyContent);
    dom.historyContent.append(
      el("p", { className: "muted", text: "Opening selected run…" })
    );
    try {
      const run = await fetchJson(`/api/runs/${encodeURIComponent(runId)}`);
      closeHistory();
      dom.reflectionInput.value = "";
      renderRun(run);
      dom.resultsSection.hidden = false;
      scrollToElement(dom.resultsSection);
    } catch (error) {
      renderHistoryError(error);
    }
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      normalizeExecutionMode,
      resolveExecutionMode,
      executionModeIssueMessage,
    };
  }
})();
