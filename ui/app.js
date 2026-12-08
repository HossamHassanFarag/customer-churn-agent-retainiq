const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];

let currentCustomer = {};
let lastPrediction = null;

const fields = [
  ["gender",
    "Gender",
    "select",
    [
      "Female",
      "Male",
    ],
  ],
  ["SeniorCitizen",
    "Senior citizen",
    "select",
    [
      "0",
      "1",
    ],
  ],
  ["Partner",
    "Partner",
    "select",
    [
      "Yes",
      "No",
    ],
  ],
  ["Dependents",
    "Dependents",
    "select",
    [
      "Yes",
      "No",
    ],
  ],
  ["tenure",
    "Tenure (months)",
    "number",
  ],
  ["PhoneService",
    "Phone service",
    "select",
    [
      "Yes",
      "No",
    ],
  ],
  ["MultipleLines",
    "Multiple lines",
    "select",
    [
      "No",
      "Yes",
      "No phone service",
    ],
  ],
  ["InternetService",
    "Internet service",
    "select",
    [
      "DSL",
      "Fiber optic",
      "No",
    ],
  ],
  ["OnlineSecurity",
    "Online security",
    "select",
    [
      "Yes",
      "No",
      "No internet service",
    ],
  ],
  ["OnlineBackup",
    "Online backup",
    "select",
    [
      "Yes",
      "No",
      "No internet service",
    ],
  ],
  ["DeviceProtection",
    "Device protection",
    "select",
    [
      "Yes",
      "No",
      "No internet service",
    ],
  ],
  ["TechSupport",
    "Tech support",
    "select",
    [
      "Yes",
      "No",
      "No internet service",
    ],
  ],
  ["StreamingTV",
    "Streaming TV",
    "select",
    [
      "Yes",
      "No",
      "No internet service",
    ],
  ],
  ["StreamingMovies",
    "Streaming movies",
    "select",
    [
      "Yes",
      "No",
      "No internet service",
    ],
  ],
  ["Contract",
    "Contract",
    "select",
    [
      "Month-to-month",
      "One year",
      "Two year",
    ],
  ],
  ["PaperlessBilling",
    "Paperless billing",
    "select",
    [
      "Yes",
      "No",
    ],
  ],
  ["PaymentMethod",
    "Payment method",
    "select",
    [
      "Electronic check",
      "Mailed check",
      "Bank transfer (automatic)",
      "Credit card (automatic)",
    ],
  ],
  ["MonthlyCharges",
    "Monthly charges",
    "number",
  ],
  ["TotalCharges",
    "Total charges",
    "number",
  ],
];

// ============================================================
// LOCAL UI HELPERS
// ============================================================

function toast(message) {
  const t = $("#toast");
  t.textContent = message;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2800);
}

function createIcon(name, className = "ui-icon") {
  const img = document.createElement("img");
  img.src = `/static/assets/${name}.svg`;
  img.alt = "";
  img.setAttribute("aria-hidden", "true");
  img.className = className;
  return img;
}

function createAssistantMark() {
  const mark = document.createElement("span");
  mark.className = "message-mark";
  mark.append(createIcon("bot"));
  return mark;
}

// ============================================================
// NAVIGATION
// ============================================================

function navigate(view) {
  $$(".view").forEach((v) => {
    v.classList.toggle("active", v.id === view);
  });

  $$(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
  });

  $("#crumb").textContent =
    {
      overview: "Overview",
      customer: "Customer 360",
      copilot: "Agent workspace",
      strategies: "Retention studio",
      systems: "System health",
    }[view] || view;

  window.scrollTo({ top: 0, behavior: "smooth" });
}

$$(".nav-item").forEach((b) => {
  b.addEventListener("click", () => navigate(b.dataset.view));
});

$$("[data-goto]").forEach((b) => {
  b.addEventListener("click", () => navigate(b.dataset.goto));
});

// ============================================================
// CUSTOMER FORM
// ============================================================

function buildForm() {
  const host = $("#customer-fields");
  host.innerHTML = "";

  fields.forEach(([key, label, type, options]) => {
    const wrap = document.createElement("div");
    wrap.className = "field";

    const lab = document.createElement("label");
    lab.htmlFor = "f-" + key;
    lab.textContent = label;

    let input;

    if (type === "select") {
      input = document.createElement("select");

      const blank = document.createElement("option");
      blank.value = "";
      blank.textContent = "";
      input.append(blank);

      options.forEach((v) => {
        const o = document.createElement("option");
        o.value = v;
        o.textContent = v === "0" ? "No" : v === "1" ? "Yes" : v;
        input.append(o);
      });
    } else {
      input = document.createElement("input");
      input.type = "number";
      input.step = key === "tenure" ? "1" : "0.01";
      input.min = "0";
    }

    input.id = "f-" + key;
    input.name = key;

    wrap.append(lab, input);
    host.append(wrap);
  });
}

function fillForm(data) {
  currentCustomer = { ...data };

  fields.forEach(([key]) => {
    const el = $("#f-" + key);

    if (!el) return;

    // Reset also uses this function: "undefined" now clears the input
    // instead of leaving the previous sample in place.
    el.value = data[key] !== undefined ? data[key] : "";
  });
}

function readForm() {
  const data = {};

  fields.forEach(([key, , type]) => {
    const el = $("#f-" + key);

    if (!el) return;

    const raw = el.value;

    // A blank field is missing data, not the number zero.
    if (raw === "" || raw === null) return;

    data[key] = type === "number" ? Number(raw) : raw;

    if (key === "SeniorCitizen") {
      data[key] = Number(data[key]);
    }
  });

  return data;
}

// ============================================================
// SAMPLE CUSTOMERS
// ============================================================

async function loadSamples() {
  try {
    const r = await fetch("/api/samples");

    if (!r.ok) {
      throw Error("Samples unavailable");
    }

    window.samples = await r.json();
  } catch (e) {
    toast("Could not load sample profiles");
  }
}

$("#sample-select").addEventListener("change", (e) => {
  if (!e.target.value) return;

  const sample = window.samples?.[e.target.value];

  if (sample) {
    fillForm(sample);

    toast(
      `${e.target.value[0].toUpperCase() + e.target.value.slice(1)}-risk example loaded`,
    );
  }
});

$("#reset-form").addEventListener("click", () => {
  fillForm({});
  $("#sample-select").value = "";

  $("#prediction-empty").classList.remove("hidden");
  $("#prediction-result").classList.add("hidden");

  lastPrediction = null;

  toast("Profile cleared");
});

// ============================================================
// ML PREDICTION
// ============================================================

$("#customer-form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const customer = readForm();
  const btn = $("#customer-form button[type=submit]");

  btn.disabled = true;
  btn.textContent = "Analyzing...";

  try {
    const r = await fetch("/api/predict", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ customer }),
    });

    const data = await r.json();

    if (!r.ok) {
      throw Error(data.detail?.error || data.detail || "Prediction failed");
    }

    currentCustomer = customer;
    lastPrediction = data;

    $("#prediction-empty").classList.add("hidden");
    $("#prediction-result").classList.remove("hidden");

    $("#risk-percent").textContent =
      Math.round(data.churn_probability * 100) + "%";

    $("#risk-level").textContent =
      (data.risk_level || "UNKNOWN").toUpperCase() + " RISK";

    $("#risk-level").style.color =
      data.risk_level === "High"
        ? "#dc5555"
        : data.risk_level === "Medium"
          ? "#d97706"
          : "#16a36a";

    $("#risk-prediction").textContent = "Churn: " + data.prediction;

    toast("Churn assessment completed");
  } catch (err) {
    toast(String(err.message));
  } finally {
    btn.disabled = false;
    btn.innerHTML = "Run risk assessment <span>↗</span>";
  }
});

// ============================================================
// CONTINUE TO AGENT
// ============================================================

$("#continue-agent").addEventListener("click", () => {
  navigate("copilot");

  $("#chat-input").value =
    "Analyze this customer and recommend an appropriate retention strategy.";

  $("#chat-input").focus();
});

// ============================================================
// CHAT MESSAGES
// ============================================================

function addMessage(text, who) {
  const box = document.createElement("div");

  box.className = who === "user" ? "user-message" : "assistant-message";

  if (who === "user") {
    box.style.cssText = `
      display: flex;
      justify-content: flex-end;
      margin: 15px 0;
    `;

    const bubble = document.createElement("div");

    bubble.style.cssText = `
      background: #eff6ff;
      border: 1px solid #dbeafe;
      color: #172b4d;
      border-radius: 10px 0 10px 10px;
      padding: 12px 15px;
      max-width: 80%;
      font-size: 11px;
      line-height: 1.7;
      white-space: pre-wrap;
    `;

    bubble.textContent = text;
    box.append(bubble);
  } else {
    box.append(createAssistantMark());

    const bubble = document.createElement("div");

    bubble.style.cssText = `
      background: #ffffff;
      border: 1px solid #e5eaf2;
      border-radius: 0 10px 10px 10px;
      padding: 13px 15px;
      max-width: 88%;
      font-size: 11px;
      line-height: 1.75;
      color: #172b4d;
      white-space: pre-wrap;
      box-shadow: 0 3px 14px rgba(25, 50, 90, 0.045);
    `;

    bubble.textContent = text;
    box.append(bubble);
  }

  $("#chat-messages").append(box);

  $("#chat-messages").scrollTop = $("#chat-messages").scrollHeight;
}

// ============================================================
// AGENT EXECUTION TRACE
// ============================================================

function renderTrace(logs = []) {
  const host = $("#trace-list");

  host.innerHTML = "";

  // The decision rows stay visible so their reasons can be read, but
  // only real tool executions count against the five-step limit.
  const entries = logs.filter((x) => x.action);
  const toolCount = logs.filter((x) => x.node === "tool").length;

  $("#trace-count").textContent = Math.min(toolCount, 5) + " / 5";

  if (!entries.length) {
    const placeholder = document.createElement("div");
    placeholder.className = "trace-placeholder";

    placeholder.append(createIcon("scan-search"));

    const title = document.createElement("strong");
    title.textContent = "No tool activity";

    const description = document.createElement("p");
    description.textContent =
      "The agent completed without recorded tool actions.";

    placeholder.append(title, description);
    host.append(placeholder);

    return;
  }

  entries.forEach((item) => {
    const el = document.createElement("div");
    el.className = "trace-item";

    const label =
      {
        ml_prediction: "ML · Churn prediction",
        vector_search: "CHROMA · Semantic retrieval",
        graph_query: "NEO4J · Relationship query",
        final: "Final response",
        ask_user: "Request information",
      }[item.action] || item.action;

    const reason = item.reason || "Action selected by the agent";

    const result = item.tool_output;

    const meta = document.createElement("small");

    const nodeLabel = {
      decision: "DECISION",
      tool: "TOOL",
      final: "FINAL ANSWER",
      ask_user: "REQUEST INFORMATION",
    }[item.node] || "STEP";

    meta.textContent =
      `ITERATION ${item.iteration ?? "—"} · ${nodeLabel}`;

    const heading = document.createElement("strong");
    heading.textContent = label;

    const description = document.createElement("p");

    description.textContent =
      reason +
      (result
        ? result.success === false
          ? " · Tool reported an error"
          : " · Tool returned a result"
        : "");

    el.append(meta, heading, description);
    host.append(el);
  });
}

// ============================================================
// AI CHAT / LANGGRAPH AGENT
// ============================================================

$("#chat-form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const input = $("#chat-input");
  const message = input.value.trim();

  if (!message) return;

  addMessage(message, "user");

  input.value = "";

  const loading = document.createElement("div");
  loading.className = "assistant-message";

  loading.append(createAssistantMark());

  const loadingContent = document.createElement("div");

  const loadingTitle = document.createElement("strong");
  loadingTitle.textContent = "Agent is working...";

  const loadingDescription = document.createElement("p");
  loadingDescription.textContent =
    "Choosing the next action and collecting evidence.";

  loadingContent.append(loadingTitle, loadingDescription);
  loading.append(loadingContent);

  $("#chat-messages").append(loading);

  $("#chat-messages").scrollTop = $("#chat-messages").scrollHeight;

  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        message,
        customer: readForm(),
      }),
    });

    const data = await r.json();

    loading.remove();

    if (!r.ok) {
      throw Error(data.detail || "Agent request failed");
    }

    addMessage(
      data.final_answer || "The agent returned no final answer.",
      "assistant",
    );

    renderTrace(data.logs || []);

    if (data.errors?.length) {
      toast(
        "Agent completed with " + data.errors.length + " reported issue(s)",
      );
    }
  } catch (err) {
    loading.remove();

    addMessage(
      "I could not complete this request: " + err.message,
      "assistant",
    );

    renderTrace([]);

    toast("Agent request failed");
  }
});

// ============================================================
// CHAT SUGGESTIONS / CLEAR CHAT
// ============================================================

$$(".suggestions button").forEach((b) => {
  b.addEventListener("click", () => {
    $("#chat-input").value = b.textContent;
    $("#chat-form").requestSubmit();
  });
});

$("#clear-chat").addEventListener("click", () => {
  const host = $("#chat-messages");

  host.innerHTML = "";

  renderTrace([]);

  addMessage(
    "Session cleared. What would you like to investigate?",
    "assistant",
  );
});

// ============================================================
// SYSTEM HEALTH
// ============================================================

async function loadHealth() {
  try {
    const [health, tools] = await Promise.all([
      fetch("/api/health").then((r) => r.json()),
      fetch("/api/tools/status").then((r) => r.json()),
    ]);

    $("#model-status").textContent = health.checks.model ? "Ready" : "Missing";

    $("#knowledge-status").textContent = health.checks.vector_db
      ? "Present"
      : "Not built";

    const healthStatus = $("#health-status");

    if (healthStatus) {
      const degraded = health.status !== "online";

      healthStatus.textContent = degraded ? "DEGRADED" : "ONLINE";
      healthStatus.classList.toggle("off", degraded);
    }

    const labels = {
      ml: {
        title: "ML MODEL",
        icon: "chart-column",
      },
      vector: {
        title: "CHROMA VECTOR DB",
        icon: "database",
      },
      graph: {
        title: "NEO4J GRAPH",
        icon: "network",
      },
      agent: {
        title: "LANGGRAPH AGENT",
        icon: "workflow",
      },
    };

    const host = $("#system-grid");
    host.innerHTML = "";

    Object.entries(tools).forEach(([key, item]) => {
      const config = labels[key];

      if (!config) return;

      const card = document.createElement("article");
      card.className = "system-card";

      const header = document.createElement("div");
      header.className = "system-card-head";

      const icon = document.createElement("span");
      icon.className = "system-icon";
      icon.append(createIcon(config.icon));

      const state = document.createElement("span");

      state.className = "system-state " + (item.available ? "" : "off");

      state.textContent =
        item.state_label || (item.available ? "AVAILABLE" : "CHECK REQUIRED");

      const title = document.createElement("h3");
      title.textContent = config.title;

      const detail = document.createElement("p");
      detail.textContent = item.detail || "";

      header.append(icon, state);
      card.append(header, title, detail);

      host.append(card);
    });
  } catch (e) {
    toast("Could not refresh system checks");
  }
}

$("#refresh-health").addEventListener("click", loadHealth);

// ============================================================
// INITIALIZATION
// ============================================================

buildForm();
loadSamples();
loadHealth();
