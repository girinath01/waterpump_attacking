const outputEl = document.getElementById("terminal-output");
const inputEl = document.getElementById("terminal-input");
const levelEl = document.getElementById("level-value");
const tankFill = document.getElementById("tank-fill");
const pumpIcon = document.getElementById("pump-icon");
const flowIndicator = document.getElementById("flow-indicator");
const alarmLight = document.getElementById("alarm-light");
const eventStream = document.getElementById("event-stream");
const timelineStrip = document.getElementById("timeline-strip");
const alertWriter = document.getElementById("alert-writer");
const alertSafety = document.getElementById("alert-safety");
const linkA = document.getElementById("link-a");
const linkB = document.getElementById("link-b");

const objectiveItems = Array.from(
  document.querySelectorAll(".objectives li")
);

const tabs = document.querySelectorAll(".tab");
const tabContents = document.querySelectorAll(".tab-content");

function appendOutput(lines, command) {
  const block = document.createElement("div");
  block.className = "event";
  if (command) {
    const cmd = document.createElement("div");
    cmd.textContent = `shocklab@attacker:~$ ${command}`;
    cmd.style.color = "#7cf1b7";
    block.appendChild(cmd);
  }
  lines.forEach((line) => {
    const lineEl = document.createElement("div");
    lineEl.textContent = line;
    block.appendChild(lineEl);
  });
  outputEl.appendChild(block);
  outputEl.scrollTop = outputEl.scrollHeight;
}

async function sendCommand(command) {
  if (!command) return;
  const response = await fetch("/action", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command }),
  });
  const data = await response.json();
  appendOutput(data.output, command);
  applyState(data.state);
  pulseLinks();
}

function applyState(state) {
  levelEl.textContent = `${state.level}%`;
  tankFill.style.height = `${state.level}%`;

  pumpIcon.classList.toggle("active", state.pump_on);
  flowIndicator.classList.toggle("active", state.pump_on);

  alarmLight.classList.toggle("active", state.alarm);
  alertSafety.classList.toggle("active", state.alarm);
  alertWriter.classList.toggle("active", state.unauthorized_writer);

  objectiveItems.forEach((item) => {
    const key = item.dataset.key;
    item.classList.toggle("complete", Boolean(state.objectives[key]));
  });
}

function renderEvents(events) {
  eventStream.innerHTML = "";
  events
    .slice()
    .reverse()
    .forEach((event) => {
      const el = document.createElement("div");
      el.className = "event";
      const time = new Date(event.ts * 1000).toLocaleTimeString();
      el.textContent = `[${time}] ${event.event_type}: ${event.message}`;
      eventStream.appendChild(el);
    });

  const markers = events.slice(-12);
  timelineStrip.innerHTML = "";
  markers.forEach((event) => {
    const item = document.createElement("div");
    item.className = "timeline__item";
    if (event.event_type === "PLC_STATE_CHANGE") {
      item.classList.add("pump");
    }
    if (event.event_type === "ALARM") {
      item.classList.add("alarm");
    }
    timelineStrip.appendChild(item);
  });
}

function pulseLinks() {
  [linkA, linkB].forEach((link) => {
    link.classList.remove("pulse");
    void link.offsetWidth;
    link.classList.add("pulse");
  });
}

async function poll() {
  const [stateRes, eventsRes] = await Promise.all([
    fetch("/state"),
    fetch("/events"),
  ]);
  const state = await stateRes.json();
  const events = await eventsRes.json();
  applyState(state);
  renderEvents(events);
}

inputEl.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    const command = inputEl.value.trim();
    inputEl.value = "";
    sendCommand(command);
  }
});

Array.from(document.querySelectorAll(".chip")).forEach((chip) => {
  chip.addEventListener("click", () => sendCommand(chip.dataset.cmd));
});

tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    tabs.forEach((t) => t.classList.remove("active"));
    tabContents.forEach((c) => c.classList.remove("active"));
    tab.classList.add("active");
    document
      .getElementById(`tab-${tab.dataset.tab}`)
      .classList.add("active");
  });
});

appendOutput([
  "Welcome to Water Pump Lab.",
  "Type 'help' to see available commands.",
]);

poll();
setInterval(poll, 1500);
