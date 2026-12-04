"use strict";
const $ = (id) => document.getElementById(id);
let socket,
  busy = false,
  stream = null,
  mode = "demo",
  transcript = [];
let lastTrip = null;
const initialTrip = { city: "Lisbon", duration: 3, budget: 2000 };
$("date").min = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
  .toISOString()
  .slice(0, 10);
function activity(text) {
  $("activity").textContent = text;
}
function lock(value) {
  busy = value;
  const offline = !socket || socket.readyState !== WebSocket.OPEN;
  for (const id of ["send", "plan-button", "new-trip"])
    $(id).disabled = value || offline;
  document.querySelectorAll("[data-prompt]").forEach((el) => {
    el.disabled = value || offline;
  });
}
function addMessage(role, text, sources = []) {
  const article = document.createElement("article");
  article.className = `message ${role}`;
  const label = document.createElement("div");
  label.className = "message-label";
  label.textContent =
    role === "user" ? "YOU" : role === "error" ? "A SMALL DETOUR" : "HORYZONTY";
  const content = document.createElement("div");
  content.className = "message-content";
  content.textContent = text;
  article.append(label, content);
  $("conversation").append(article);
  attachSources(article, sources);
  transcript.push({ role, text, sources });
  $("export").disabled = false;
  scrollChat();
  return { article, content, record: transcript[transcript.length - 1] };
}
function attachSources(article, sources) {
  if (!Array.isArray(sources) || !sources.length) return;
  const el = document.createElement("div");
  el.className = "sources";
  el.textContent = "Sources · " + sources.map(String).join(" · ");
  article.append(el);
}
function scrollChat() {
  $("conversation").scrollTop = $("conversation").scrollHeight;
}
function tripFields() {
  const trip = {
    city: $("city").value.trim(),
    duration: Number($("days").value),
    budget: Number($("budget").value),
  };
  if ($("date").value) trip.departure_date = $("date").value;
  return trip;
}
function send(message, forceTrip = false) {
  if (busy || !socket || socket.readyState !== WebSocket.OPEN) return;
  if (!$("trip-form").reportValidity() || !message.trim()) return;
  const current = tripFields();
  // Unchanged fields should not override a new destination/budget mentioned in chat.
  const trip =
    forceTrip || mode === "demo" || !lastTrip
      ? current
      : Object.fromEntries(
          Object.entries(current).filter(
            ([key, value]) => lastTrip[key] !== value,
          ),
        );
  socket.send(
    JSON.stringify({ type: "message", message: message.trim(), trip }),
  );
  lastTrip = current;
  addMessage("user", message.trim());
  $("message").value = "";
  lock(true);
  activity(
    mode === "demo" ? "Building your example…" : "Researching your trip…",
  );
}
function connect() {
  if (socket) socket.close();
  const currentSocket = new WebSocket(
    `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`,
  );
  socket = currentSocket;
  $("connection").textContent = "Connecting…";
  $("reconnect").hidden = true;
  lock(false);
  currentSocket.onopen = () => {
    if (socket !== currentSocket) return;
    $("connection").textContent = "Connected locally";
    $("connection-dot").classList.add("online");
    lastTrip = null;
    lock(false);
  };
  currentSocket.onclose = () => {
    if (socket !== currentSocket) return;
    $("connection").textContent = "Disconnected";
    $("connection-dot").classList.remove("online");
    $("reconnect").hidden = false;
    stream = null;
    lock(false);
    activity("Reconnect to start a new session. Your notes stay visible.");
  };
  currentSocket.onerror = () => {
    if (socket === currentSocket)
      activity("Connection unavailable. Check that the backend is running.");
  };
  currentSocket.onmessage = ({ data }) => {
    if (socket !== currentSocket) return;
    let event;
    try {
      event = JSON.parse(data);
    } catch {
      activity("Received an unreadable response.");
      return;
    }
    if (event.type === "response")
      addMessage("assistant", String(event.content || ""), event.sources);
    if (event.type === "stream_start")
      stream = addMessage("assistant", event.prefix || "");
    if (event.type === "stream_chunk") {
      if (!stream) stream = addMessage("assistant", "");
      stream.record.text += String(event.content || "");
      stream.content.textContent = stream.record.text;
      scrollChat();
    }
    if (event.type === "stream_end" && stream) {
      if (typeof event.content === "string") {
        stream.record.text = event.content;
        stream.content.textContent = event.content;
      }
      attachSources(stream.article, event.sources);
      stream.record.sources = event.sources || [];
      stream = null;
    }
    if (event.type === "state_update") {
      const state = event.state || {};
      if (state.destination) {
        $("current-city").textContent = state.destination;
        $("city").value = state.destination;
      }
      if (state.duration) $("days").value = state.duration;
      if (state.departure_date) $("date").value = state.departure_date;
      if (state.budget != null) {
        const amount = Number(
          String(state.budget).replace(" PLN", "").replaceAll(",", ""),
        );
        if (Number.isFinite(amount)) $("budget").value = amount;
      }
      lastTrip = tripFields();
    }
    if (event.type === "mode_update")
      activity(`Working on ${String(event.mode).replaceAll("_", " ")}…`);
    if (event.type === "error") {
      addMessage("error", event.content);
      stream = null;
      lock(false);
      activity("You can adjust your request and try again.");
    }
    if (event.type === "done") {
      lock(false);
      activity("Ready for your next idea.");
    }
    if (event.type === "session_reset") {
      transcript = [];
      stream = null;
      lastTrip = null;
      $("conversation").replaceChildren();
      $("city").value = initialTrip.city;
      $("days").value = initialTrip.duration;
      $("budget").value = initialTrip.budget;
      $("date").value = "";
      $("current-city").textContent = initialTrip.city;
      addMessage("assistant", "A fresh page. Where shall we go next?");
      lock(false);
      activity("New trip started.");
    }
  };
}
$("trip-form").addEventListener("submit", (e) => {
  e.preventDefault();
  send(
    `Plan a ${$("days").value}-day trip to ${$("city").value} with a budget of ${$("budget").value} PLN.`,
    true,
  );
});
$("chat-form").addEventListener("submit", (e) => {
  e.preventDefault();
  send($("message").value);
});
$("message").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    send($("message").value);
  }
});
document
  .querySelectorAll("[data-prompt]")
  .forEach((el) => el.addEventListener("click", () => send(el.dataset.prompt)));
$("new-trip").addEventListener("click", () => {
  if (!busy && socket?.readyState === WebSocket.OPEN) {
    lock(true);
    socket.send(JSON.stringify({ type: "reset" }));
  }
});
$("reconnect").addEventListener("click", connect);
$("export").addEventListener("click", () => {
  const text =
    "# Horyzonty travel notebook\n\nMode: " +
    mode +
    "\nEstimates only. Verify before booking.\n\n" +
    transcript
      .map(
        (m) => `## ${m.role}\n\n${m.text}\n\n${(m.sources || []).join("\n")}`,
      )
      .join("\n\n");
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/markdown;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "horyzonty-travel-notes.md";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
async function start() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error("Config unavailable");
    const config = await response.json();
    mode = config.mode;
    $("mode").textContent = mode === "demo" ? "Demo workspace" : "Local AI";
    $("notice").textContent =
      mode === "demo"
        ? "DEMO MODE · Explore the interface without API keys or models. Plans use a fixed template and your trip fields; free-text requests are not interpreted. All prices are illustrative."
        : "LOCAL AI · Ollama + Neo4j + Chroma. Sample and generated travel details are unverified. External providers may be contacted; no reservations are made.";
    connect();
  } catch {
    $("notice").textContent =
      "Cannot load the workspace. Start the server and reload this page.";
    lock(true);
  }
}
start();
