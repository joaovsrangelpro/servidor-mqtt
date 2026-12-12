"use strict";
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="rover-control"]').content;
const source = crypto.randomUUID();
const keys = new Set();
let current = null;
let sequence = 0;
let moving = false;
let emergency = false;
let streamInFlight = false;
let driveUpdatePending = false;
let gamepadHeld = false;

async function control(name, payload = {}, domain = "mqtt", extra = {}) {
  try {
    const response = await fetch("/api/control", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Rover-Control": token},
      body: JSON.stringify({name, payload, domain, issued_ms: Date.now(), ...extra})
    });
    if (!response.ok) {
      const result = await response.json();
      throw new Error(result.error || "Comando rejeitado");
    }
    if (domain === "mqtt") {
      const lastCommand = $("last-command");
      const status = "Enviado pela estação · cmd/" + name;
      if (lastCommand.textContent !== status) lastCommand.textContent = status;
      lastCommand.hidden = false;
      $("notice").hidden = true;
    }
  } catch (error) {
    $("notice").textContent = error.message;
    $("notice").hidden = false;
  }
}

const directions = new Set(["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"]);
// COMPENSAÇÃO TEMPORÁRIA (10/12/2026): os lados físicos dos motores do rover03 estão
// trocados (ver Firmware_V3_Rover03/LEIA-ME.md). Os botões ←/→ do painel já foram
// invertidos em index.html. Este mapa faz as setas do teclado enviarem o mesmo
// cmd/vel dos botões correspondentes: tecla ← = botão ← (angular < 0), tecla → = botão
// → (angular > 0). Remover junto com a troca dos botões quando o firmware for corrigido.
const keyboardDirections = {ArrowUp: "ArrowUp", ArrowDown: "ArrowDown",
                            ArrowLeft: "ArrowRight", ArrowRight: "ArrowLeft"};
function readGamepad() {
  const settings = current?.gamepad;
  const pad = settings && navigator.getGamepads?.()[settings.index];
  if (!pad || !pad.buttons[settings.deadman_button]?.pressed) return {held: false, values: [0, 0]};
  const axis = (index, inverted) => {
    const value = pad.axes[index] ?? 0;
    return Math.abs(value) < settings.dead_zone ? 0 : value * (inverted ? -1 : 1);
  };
  return {held: true, values: [axis(settings.linear_axis, settings.invert_linear),
                               axis(settings.angular_axis, settings.invert_angular)]};
}
function manual() {
  return current?.connected && current?.status === "online" && current?.mode === "MANUAL";
}
function sendZero() {
  if (!moving) return;
  moving = false;
  void control("vel", {linear: 0, angular: 0}, "mqtt", {source, seq: ++sequence});
}
async function updateDrive() {
  const gamepad = readGamepad();
  if (gamepad.held && !gamepadHeld && document.hasFocus()) emergency = false;
  gamepadHeld = gamepad.held;
  if (!manual() || emergency || document.hidden || !document.hasFocus()) {
    sendZero();
    return;
  }
  const scale = Number($("speed").value) / 100;
  const [gameLinear, gameAngular] = gamepad.values;
  const linear = (Number(keys.has("ArrowUp")) - Number(keys.has("ArrowDown")) || gameLinear) * scale;
  const angular = (Number(keys.has("ArrowLeft")) - Number(keys.has("ArrowRight")) || gameAngular) * scale;
  if (!linear && !angular) {
    sendZero();
    return;
  }
  if (!streamInFlight) {
    moving = streamInFlight = true;
    await control("vel", {linear, angular}, "mqtt", {source, seq: ++sequence});
    streamInFlight = false;
    if (driveUpdatePending) {
      driveUpdatePending = false;
      void updateDrive();
    }
  }
}
function release() {
  keys.clear();
  sendZero();
}
function pressDirection(direction) {
  if (keys.has(direction)) return;
  if (!keys.size && !readGamepad().held) emergency = false;
  keys.add(direction);
  if (streamInFlight) driveUpdatePending = true;
  else void updateDrive();
}
window.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    $("stop").click();
    return;
  }
  if (directions.has(event.key) && !["INPUT", "SELECT", "TEXTAREA"].includes(event.target.tagName)) {
    event.preventDefault();
    if (!event.repeat) pressDirection(keyboardDirections[event.key]);
  }
});
window.addEventListener("keyup", event => {
  keys.delete(keyboardDirections[event.key] ?? event.key);
  if (!keys.size && !readGamepad().held) sendZero();
});
window.addEventListener("blur", release);
document.addEventListener("visibilitychange", () => { if (document.hidden) release(); });
for (const button of document.querySelectorAll("[data-drive]")) {
  button.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    event.preventDefault();
    button.setPointerCapture(event.pointerId);
    pressDirection(button.dataset.drive);
  });
  for (const eventName of ["pointerup", "pointercancel", "lostpointercapture"]) {
    button.addEventListener(eventName, () => {
      keys.delete(button.dataset.drive);
      if (!keys.size && !readGamepad().held) sendZero();
    });
  }
}
$("stop").addEventListener("click", () => {
  emergency = true;
  release();
  void control("stop");
});
$("speed").addEventListener("input", event => {
  $("speed-value").textContent = event.target.value + "%";
});
for (const button of document.querySelectorAll("[data-mode]")) {
  button.addEventListener("click", () => {
    release();
    void control("mode", {mode: button.dataset.mode});
  });
}
for (const button of document.querySelectorAll("[data-preset]")) {
  button.addEventListener("click", () => void control("arm_preset", {preset: button.dataset.preset}));
}
for (const button of document.querySelectorAll("[data-simulation]")) {
  button.addEventListener("click", () => void control(button.dataset.simulation, {}, "simulation"));
}
$("arm").addEventListener("submit", event => {
  event.preventDefault();
  const fields = new FormData(event.currentTarget);
  void control("arm_joint", {joint: fields.get("joint"), angle: Number(fields.get("angle"))});
});
$("whip").addEventListener("click", () => void control("whip", {}, "video", {enabled: !current.video.enabled}));

function showCamera(id, url, kind, reload = false) {
  const region = $(id);
  if (!url) return;
  if (reload || region.dataset.url !== url) {
    const el = document.createElement(kind === "frame" ? "iframe" : "img");
    if (kind === "frame") {
      el.title = id === "pov" ? "Vídeo do rover" : "Vídeo da arena";
      el.allow = "autoplay; fullscreen";
      el.loading = "eager";
    } else {
      el.alt = id === "pov" ? "Visão do rover" : "Câmera da arena";
    }
    el.src = url;
    region.replaceChildren(el);
    region.dataset.url = url;
  }
  if (url.startsWith("/") && kind === "image") region.firstChild.src = url + "?t=" + Date.now();
}
$("arena-reload").addEventListener("click", () => {
  if (current) showCamera("arena", current.video.arena_url, current.video.arena_kind, true);
});
function fillList(id, results, fallback) {
  $(id).replaceChildren(...(results.length ? results : [fallback]).map(text => {
    const li = document.createElement("li");
    li.textContent = text;
    return li;
  }));
}
function clock(ms) {
  const seconds = Math.floor(ms / 1000);
  return String(Math.floor(seconds / 60)).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0");
}
function render(s, reconnected) {
  const online = s.connected && s.status === "online";
  $("connection").textContent = s.video_only ? "Teste de vídeo" : !s.connected ? "MQTT desconectado" : online ? "Rover online" : "Rover offline";
  $("connection").classList.toggle("connected", online);
  $("stop").hidden = $("stop").disabled = s.video_only;
  document.querySelector(".operator").hidden = s.video_only;
  document.querySelector(".video-control").hidden = s.video_only;
  document.querySelector(".arena-time").hidden = s.video_only;
  $("round-status").hidden = s.video_only;
  $("state").textContent = online ? s.state : "—";
  $("mode").textContent = online ? s.mode : "—";
  $("battery").textContent = s.battery ?
    [s.battery.pct?.toFixed(0) + "%", s.battery.v?.toFixed(2) + " V", s.battery.i?.toFixed(2) + " A",
     s.battery.simulated ? "simulada" : ""].filter(Boolean).join(" / ") : "—";
  $("tags").textContent = (s.mission?.tags ?? []).map(tag => "#" + tag.id + " " + tag.status).join(" · ") || "—";
  $("autonomy").hidden = !online || !["NAVEGACAO", "BUSCA_ARTEFATO"].includes(s.state);
  for (const button of document.querySelectorAll("[data-mode]")) {
    button.setAttribute("aria-pressed", String(online && button.dataset.mode === s.mode));
    button.disabled = !online || (button.dataset.mode === "MANUAL" && !$("autonomy").hidden);
  }
  for (const button of document.querySelectorAll("[data-drive], [data-preset], #arm button")) button.disabled = !manual();
  document.querySelector(".sim-actions").hidden = !s.simulation;
  $("sim-state").hidden = !s.local;
  if (s.local) $("sim-detail").textContent = [s.local.phase, s.local.armed ? "armado" : s.local.fault].join(" / ");
  const roundLabels = {IDLE: " aguardando", RUNNING: " em curso", PAUSED: " pausada", DONE: " encerrada"};
  const roundStatus = s.arena?.void ? " anulada" : s.arena?.current_ms >= s.arena?.time_limit_ms ?
    roundLabels.DONE : roundLabels[s.arena?.run];
  $("round-status").textContent = s.arena ? "Rodada " + s.arena.round + roundStatus : "Sem rodada";
  $("time").textContent = s.arena ? clock(s.arena.current_ms) + " / " + clock(s.arena.time_limit_ms) : "—";
  $("score").textContent = s.arena ? "Pontuação " + JSON.stringify(s.arena.points) : "Pontuação —";
  fillList("detections", s.detection.map(d => [d.artifact, d.conf === undefined ? "" : Math.round(100*d.conf) + "%",
    d.tag === undefined ? "" : "tag " + d.tag].filter(Boolean).join(" · ")), "Nenhuma identificação");
  fillList("manifest", (s.arena?.manifest ?? []).map(m => ["#" + m.tag, m.name || m.artifact,
    m.removed ? "removido" : "", m.detection_points === null ? "" : "detecção " + m.detection_points,
    m.discharge_points === null ? "" : "descarga " + m.discharge_points,
    m.autonomy_bonus === null ? "" : "bônus " + m.autonomy_bonus].filter(Boolean).join(" · ")), "Sem manifesto");
  $("whip").disabled = s.video_only || !s.video.pov || s.video.pov.startsWith("/");
  $("whip").textContent = s.video.enabled ? "Parar WHIP" : "Ativar WHIP";
  $("whip-status").textContent = s.video.whip;
  $("video-status").textContent = s.video.local ? (s.simulation ? "Simulado" : "Recebendo vídeo") : "Sem sinal";
  showCamera("pov", s.video.pov, s.video.pov?.startsWith("/") ? "image" : "frame");
  const arenaUrl = s.video.arena_url;
  const externalArena = Boolean(arenaUrl && !arenaUrl.startsWith("/"));
  showCamera("arena", arenaUrl, s.video.arena_kind, externalArena && reconnected);
  $("arena-link").hidden = $("arena-reload").hidden = !externalArena;
  if (externalArena) $("arena-link").href = arenaUrl;
}
async function refresh() {
  try {
    const response = await fetch("/api/status", {cache: "no-store"});
    if (!response.ok) throw new Error("Ground station indisponível");
    const next = await response.json();
    const reconnected = next.connected && !current?.connected;
    current = next;
    render(current, reconnected);
  } catch {
    current = null;
    release();
    $("connection").classList.remove("connected");
    $("connection").textContent = "Ground station indisponível";
  } finally {
    setTimeout(refresh, 350);
  }
}
setInterval(updateDrive, 100);
void refresh();
