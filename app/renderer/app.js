const API = window.logiBridge ? window.logiBridge.apiBase : "http://127.0.0.1:47621";

const BUTTON_META = {
  "0x0052": "Middle button",
  "0x00C4": "Top button (Mode shift)",
  "0x0056": "Forward button",
  "0x0053": "Back button",
  "0x00C3": "Gesture button",
  THUMB_WHEEL: "Thumb wheel",
};

const THUMBWHEEL_LABELS = {
  default: "Horizontal scroll",
  tabs: "Switch tabs",
  volume: "Volume",
  zoom: "Zoom in/out",
  brightness: "Brightness",
  workspaces: "Workspaces",
  nav: "Forward / Back",
  custom: "Custom shortcuts",
};

const ACTION_CATALOG = [
  { type: "Gestures", title: "Gesture button (4-Way)", sub: "Hold & swipe Up / Down / Left / Right" },
  { type: "SmartAction", title: "Smart Action (Macro)", sub: "Run a multi-step automated sequence" },
  { type: "Keypress", title: "Keyboard / Mouse shortcut", sub: "Assign any key combo, media key, or click" },
  { type: "DPIShift", title: "DPI Shift (Precision Hold)", sub: "Hold for slow precision cursor (CAD / KiCad)" },
  { type: "ToggleSmartShift", title: "Wheel mode shift", sub: "Toggle MagSpeed Ratchet / Free-Spin" },
  { type: "CycleDPI", title: "Cycle DPI", sub: "Step through pointer speed presets" },
  { type: "ChangeHost", title: "Easy-Switch", sub: "Switch to Host 1, 2, or 3" },
  { type: "Command", title: "Run Linux command", sub: "Launch an app or shell script" },
  { type: "Default", title: "Default (Native)", sub: "Standard hardware button behavior" },
  { type: "None", title: "Do nothing", sub: "Disable this button" },
];

const GESTURE_PRESETS = {
  workspaces: {
    mode: "OnRelease",
    click: { type: "Keypress", keys: ["KEY_LEFTMETA"] },
    gestures: {
      Up: { type: "Keypress", keys: ["KEY_LEFTMETA", "KEY_UP"] },
      Down: { type: "Keypress", keys: ["KEY_LEFTMETA", "KEY_DOWN"] },
      Left: { type: "Keypress", keys: ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_LEFT"] },
      Right: { type: "Keypress", keys: ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_RIGHT"] },
    },
  },
  media: {
    mode: "Continuous",
    click: { type: "Keypress", keys: ["KEY_PLAYPAUSE"] },
    gestures: {
      Up: { type: "Keypress", keys: ["KEY_VOLUMEUP"] },
      Down: { type: "Keypress", keys: ["KEY_VOLUMEDOWN"] },
      Left: { type: "Keypress", keys: ["KEY_PREVIOUSSONG"] },
      Right: { type: "Keypress", keys: ["KEY_NEXTSONG"] },
    },
  },
  zoom: {
    mode: "Continuous",
    click: { type: "Keypress", keys: ["KEY_LEFTCTRL", "KEY_0"] },
    gestures: {
      Up: { type: "Keypress", keys: ["KEY_LEFTCTRL", "KEY_EQUAL"] },
      Down: { type: "Keypress", keys: ["KEY_LEFTCTRL", "KEY_MINUS"] },
      Left: { type: "Keypress", keys: ["KEY_LEFTALT", "KEY_LEFT"] },
      Right: { type: "Keypress", keys: ["KEY_LEFTALT", "KEY_RIGHT"] },
    },
  },
  arrows: {
    mode: "OnRelease",
    click: { type: "Keypress", keys: ["KEY_LEFTMETA"] },
    gestures: {
      Up: { type: "Keypress", keys: ["KEY_UP"] },
      Down: { type: "Keypress", keys: ["KEY_DOWN"] },
      Left: { type: "Keypress", keys: ["KEY_LEFT"] },
      Right: { type: "Keypress", keys: ["KEY_RIGHT"] },
    },
  },
};

// Grid-measured exact button coordinates on native 1:1 Top image (1024x1024) and 16:9 Side image (1344x756)
const CALLOUTS_TOP = [
  { cid: "0x0052", label: "Middle button", px: 50.6, py: 31.8, side: "right", ly: 24 },
  { cid: "0x00C4", label: "Top button", px: 50.7, py: 43.3, side: "right", ly: 46 },
  { cid: "THUMB_WHEEL", label: "Thumb wheel", px: 36.4, py: 47.2, side: "left", ly: 20 },
  { cid: "0x0056", label: "Forward", px: 35.3, py: 52.2, side: "left", ly: 39 },
  { cid: "0x0053", label: "Back", px: 36.8, py: 57.2, side: "left", ly: 58 },
  { cid: "0x00C3", label: "Gesture button", px: 29.4, py: 57.2, side: "left", ly: 77 },
];

const CALLOUTS_SIDE = [
  { cid: "0x00C4", label: "Top button", px: 58.6, py: 28.4, side: "right", ly: 20 },
  { cid: "0x0052", label: "Middle button", px: 73.5, py: 41.0, side: "right", ly: 46 },
  { cid: "0x0056", label: "Forward", px: 54.0, py: 49.4, side: "right", ly: 74 },
  { cid: "THUMB_WHEEL", label: "Thumb wheel", px: 51.6, py: 37.6, side: "left", ly: 20 },
  { cid: "0x0053", label: "Back", px: 45.8, py: 45.4, side: "left", ly: 47 },
  { cid: "0x00C3", label: "Gesture button", px: 43.0, py: 70.0, side: "left", ly: 74 },
];

const CODE_TO_LINUX = {
  ControlLeft: "KEY_LEFTCTRL",
  ControlRight: "KEY_RIGHTCTRL",
  ShiftLeft: "KEY_LEFTSHIFT",
  ShiftRight: "KEY_RIGHTSHIFT",
  AltLeft: "KEY_LEFTALT",
  AltRight: "KEY_RIGHTALT",
  MetaLeft: "KEY_LEFTMETA",
  MetaRight: "KEY_RIGHTMETA",
  Escape: "KEY_ESC",
  Tab: "KEY_TAB",
  Space: "KEY_SPACE",
  Enter: "KEY_ENTER",
  Backspace: "KEY_BACKSPACE",
  Delete: "KEY_DELETE",
  Insert: "KEY_INSERT",
  ArrowUp: "KEY_UP",
  ArrowDown: "KEY_DOWN",
  ArrowLeft: "KEY_LEFT",
  ArrowRight: "KEY_RIGHT",
  Home: "KEY_HOME",
  End: "KEY_END",
  PageUp: "KEY_PAGEUP",
  PageDown: "KEY_PAGEDOWN",
  Minus: "KEY_MINUS",
  Equal: "KEY_EQUAL",
  BracketLeft: "KEY_LEFTBRACE",
  BracketRight: "KEY_RIGHTBRACE",
  Backslash: "KEY_BACKSLASH",
  Semicolon: "KEY_SEMICOLON",
  Quote: "KEY_APOSTROPHE",
  Backquote: "KEY_GRAVE",
  Comma: "KEY_COMMA",
  Period: "KEY_DOT",
  Slash: "KEY_SLASH",
};

function domCodeToLinuxKey(code) {
  if (CODE_TO_LINUX[code]) return CODE_TO_LINUX[code];
  if (code.startsWith("Key") && code.length === 4) return "KEY_" + code[3].toUpperCase();
  if (code.startsWith("Digit") && code.length === 6) return "KEY_" + code[5];
  if (/^F([1-9]|1[0-9]|20)$/.test(code)) return "KEY_" + code;
  return null;
}

function prettyKey(k) {
  return k
    .replace("KEY_LEFTCTRL", "Ctrl")
    .replace("KEY_RIGHTCTRL", "RCtrl")
    .replace("KEY_LEFTSHIFT", "Shift")
    .replace("KEY_RIGHTSHIFT", "RShift")
    .replace("KEY_LEFTALT", "Alt")
    .replace("KEY_RIGHTALT", "RAlt")
    .replace("KEY_LEFTMETA", "Super")
    .replace("BTN_DOUBLE_LEFT", "Double Click")
    .replace("BTN_MIDDLE", "Middle Click")
    .replace("BTN_SIDE", "Mouse Back")
    .replace("BTN_EXTRA", "Mouse Forward")
    .replace("KEY_", "");
}

const MODIFIER_ORDER = [
  "KEY_LEFTCTRL",
  "KEY_RIGHTCTRL",
  "KEY_LEFTSHIFT",
  "KEY_RIGHTSHIFT",
  "KEY_LEFTALT",
  "KEY_RIGHTALT",
  "KEY_LEFTMETA",
  "KEY_RIGHTMETA",
];

function normalizeKeyOrder(keys) {
  const unique = [];
  for (const k of keys || []) {
    if (k && !unique.includes(k)) unique.push(k);
  }
  const mods = unique.filter((k) => MODIFIER_ORDER.includes(k));
  mods.sort((a, b) => MODIFIER_ORDER.indexOf(a) - MODIFIER_ORDER.indexOf(b));
  const rest = unique.filter((k) => !MODIFIER_ORDER.includes(k));
  return [...mods, ...rest];
}

const TOKEN_ALIASES = {
  CTRL: "KEY_LEFTCTRL",
  CONTROL: "KEY_LEFTCTRL",
  CRT: "KEY_LEFTCTRL",
  CTL: "KEY_LEFTCTRL",
  LCTRL: "KEY_LEFTCTRL",
  RCTRL: "KEY_RIGHTCTRL",
  SHIFT: "KEY_LEFTSHIFT",
  LSHIFT: "KEY_LEFTSHIFT",
  RSHIFT: "KEY_RIGHTSHIFT",
  ALT: "KEY_LEFTALT",
  LALT: "KEY_LEFTALT",
  RALT: "KEY_RIGHTALT",
  SUPER: "KEY_LEFTMETA",
  WIN: "KEY_LEFTMETA",
  META: "KEY_LEFTMETA",
  CMD: "KEY_LEFTMETA",
  ESC: "KEY_ESC",
  ESCAPE: "KEY_ESC",
  ENTER: "KEY_ENTER",
  RETURN: "KEY_ENTER",
  TAB: "KEY_TAB",
  SPACE: "KEY_SPACE",
  BACKSPACE: "KEY_BACKSPACE",
  BKSP: "KEY_BACKSPACE",
  DEL: "KEY_DELETE",
  DELETE: "KEY_DELETE",
  INS: "KEY_INSERT",
  INSERT: "KEY_INSERT",
  UP: "KEY_UP",
  DOWN: "KEY_DOWN",
  LEFT: "KEY_LEFT",
  RIGHT: "KEY_RIGHT",
  HOME: "KEY_HOME",
  END: "KEY_END",
  PGUP: "KEY_PAGEUP",
  PAGEUP: "KEY_PAGEUP",
  PGDN: "KEY_PAGEDOWN",
  PAGEDOWN: "KEY_PAGEDOWN",
  PRTSC: "KEY_SYSRQ",
  PRINT: "KEY_SYSRQ",
  SCREENSHOT: "KEY_SYSRQ",
  MUTE: "KEY_MUTE",
  VOLUP: "KEY_VOLUMEUP",
  VOLDOWN: "KEY_VOLUMEDOWN",
  PLAY: "KEY_PLAYPAUSE",
  MINUS: "KEY_MINUS",
  "-": "KEY_MINUS",
  EQUAL: "KEY_EQUAL",
  "=": "KEY_EQUAL",
  "+": "KEY_EQUAL",
  "[": "KEY_LEFTBRACE",
  "]": "KEY_RIGHTBRACE",
  "\\": "KEY_BACKSLASH",
  ";": "KEY_SEMICOLON",
  "'": "KEY_APOSTROPHE",
  "`": "KEY_GRAVE",
  ",": "KEY_COMMA",
  ".": "KEY_DOT",
  "/": "KEY_SLASH",
};

function parseManualCombo(rawText) {
  if (!rawText) return [];
  const tokens = rawText
    .trim()
    .split(/[\s+,]+/)
    .map((t) => t.trim().toUpperCase())
    .filter(Boolean);

  const out = [];
  for (const tok of tokens) {
    if (tok.startsWith("KEY_") || tok.startsWith("BTN_")) {
      out.push(tok);
    } else if (TOKEN_ALIASES[tok]) {
      out.push(TOKEN_ALIASES[tok]);
    } else if (/^[A-Z0-9]$/.test(tok)) {
      out.push(`KEY_${tok}`);
    } else if (/^F([1-9]|1[0-9]|20)$/.test(tok)) {
      out.push(`KEY_${tok}`);
    }
  }
  return normalizeKeyOrder(out);
}

const state = {
  screen: "device",
  view: "top",
  status: null,
  config: null,
  selectedCid: "0x00C3",
  searchQuery: "",
  recordingTarget: null,
  recordingMode: "chord", // "chord" (press together) | "step" (tap 1 key at a time)
  activeGestureSlot: null, // "Click" | "Up" | "Down" | "Left" | "Right"
  recordedKeys: new Set(),
  draftButton: null,
  draftThumbwheel: null,
  selectedSaId: null,
  draftSa: null,
  flow: null,
};

async function apiGet(path) {
  const res = await fetch(`${API}${path}`);
  return res.json();
}

async function apiPost(path, body = {}) {
  const res = await fetch(`${API}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

async function apiDelete(path) {
  const res = await fetch(`${API}${path}`, { method: "DELETE" });
  return res.json();
}

function getActiveProfile() {
  if (!state.config) return null;
  return (
    state.config.profiles.find((p) => p.id === state.config.active_profile_id) ||
    state.config.profiles[0]
  );
}

function summarizeAction(cid, prof) {
  if (!prof) return "Default";
  if (cid === "THUMB_WHEEL") {
    const mode = (prof.thumbwheel && prof.thumbwheel.mode) || "default";
    return THUMBWHEEL_LABELS[mode] || mode;
  }
  const bcfg = prof.buttons && prof.buttons[cid];
  if (!bcfg || !bcfg.type || bcfg.type === "Default") return "Default";
  if (bcfg.type === "ToggleSmartShift") return "Wheel mode shift";
  if (bcfg.type === "Gestures") return "4-Way Gestures";
  if (bcfg.type === "DPIShift") return `DPI Shift (${bcfg.shift_dpi || 400})`;
  if (bcfg.type === "SmartAction") {
    const sa = (state.config.smart_actions || []).find((s) => s.id === bcfg.smart_action_id);
    return sa ? `⚡ ${sa.name}` : "⚡ Smart Action";
  }
  if (bcfg.type === "CycleDPI") return "Cycle DPI";
  if (bcfg.type === "ChangeHost") return `Host ${(bcfg.host || 0) + 1}`;
  if (bcfg.type === "Command") return "Shell command";
  if (bcfg.type === "None") return "Disabled";
  if (bcfg.type === "Keypress") {
    const keys = bcfg.keys || [];
    if (!keys.length) return "Shortcut";
    const joined = keys.map(prettyKey).join(" + ");
    if (joined === "Ctrl + C") return "Copy (Ctrl+C)";
    if (joined === "Ctrl + V") return "Paste (Ctrl+V)";
    if (joined === "Ctrl + Z") return "Undo (Ctrl+Z)";
    return joined;
  }
  return bcfg.type;
}

function summarizeGestureSlot(slot) {
  if (!slot || !slot.type || slot.type === "None") return "Disabled";
  if (slot.type === "ToggleSmartShift") return "Wheel mode shift";
  if (slot.type === "CycleDPI") return "Cycle DPI";
  if (slot.type === "Keypress" && slot.keys && slot.keys.length) {
    return slot.keys.map(prettyKey).join(" + ");
  }
  return "—";
}

function flashSaved() {
  const b = document.getElementById("savedBadge");
  b.classList.add("show");
  clearTimeout(flashSaved._t);
  flashSaved._t = setTimeout(() => b.classList.remove("show"), 1500);
}

async function autoCommitCurrentButton() {
  const prof = getActiveProfile();
  if (!prof) return;

  if (state.selectedCid === "THUMB_WHEEL" && state.draftThumbwheel) {
    await apiPost(`/api/profiles/${prof.id}`, { thumbwheel: state.draftThumbwheel });
  } else if (state.draftButton) {
    if (state.draftButton.type === "ChangeHost") {
      state.draftButton.host = Number(document.getElementById("changeHostSelect").value);
    } else if (state.draftButton.type === "Command") {
      state.draftButton.command = document.getElementById("commandInput").value;
    } else if (state.draftButton.type === "SmartAction") {
      const sel = document.getElementById("smartActionSelect");
      if (sel && sel.value) state.draftButton.smart_action_id = sel.value;
    }
    const updatedButtons = { ...(prof.buttons || {}), [state.selectedCid]: state.draftButton };
    await apiPost(`/api/profiles/${prof.id}`, { buttons: updatedButtons });
  }

  const [status, config] = await Promise.all([apiGet("/api/status"), apiGet("/api/config")]);
  state.status = status;
  state.config = config;
  renderStatus();
  renderCallouts();
  renderPointAndScroll();
  flashSaved();
}

function setScreen(name) {
  state.screen = name;
  const isDevice = name === "device";
  document.getElementById("homeScreen").classList.toggle("hidden", isDevice);
  document.getElementById("deviceScreen").classList.toggle("hidden", !isDevice);
  document.getElementById("backToHomeBtn").classList.toggle("hidden", !isDevice);
  document.getElementById("homeWordmark").classList.toggle("hidden", isDevice);
  document.getElementById("deviceHeaderInfo").classList.toggle("hidden", !isDevice);
  document.getElementById("profilePillWrap").classList.toggle("hidden", !isDevice);
  if (isDevice) {
    requestAnimationFrame(drawLeaderLines);
  }
}

function switchTab(tabName) {
  document.querySelectorAll(".rail-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-view").forEach((v) => {
    v.classList.toggle("active", v.id === `tab-${tabName}`);
  });
  if (tabName === "buttons") {
    requestAnimationFrame(drawLeaderLines);
  }
}

function renderStatus() {
  const s = state.status;
  if (!s) return;
  const dev = s.device;
  document.getElementById("logidBanner").classList.toggle("hidden", !s.logid_conflict);

  const settings = s.settings || {};
  document.getElementById("autoSwitchAppToggle").checked = Boolean(settings.auto_switch_app);
  document.getElementById("osdEnabledToggle").checked = settings.osd_enabled !== false;
  document.getElementById("lowBatNotifyToggle").checked = settings.low_battery_notify !== false;
  document.getElementById("autoAppDot").classList.toggle("auto-on", Boolean(settings.auto_switch_app));

  const ext = s.gnome_extension || {};
  const focusedStr = s.focused_app ? ` • Focused: ${s.focused_app}` : "";
  document.getElementById("waylandBridgeStatus").textContent = ext.bridge_active
    ? `GNOME Wayland Focus Bridge: Active${focusedStr}`
    : `GNOME Wayland Bridge: ${ext.enabled ? "Enabled (re-login once on Wayland if not yet active)" : "Not enabled (XWayland fallback active)"}${focusedStr}`;

  if (dev) {
    const pct = dev.battery_percent ?? 0;
    const chgSuffix = dev.battery_status === "Charging" ? " ⚡" : "";
    document.getElementById("headerDeviceName").textContent = dev.name.toUpperCase();
    document.getElementById("headerBatPct").textContent = `${pct}%${chgSuffix}`;
    document.getElementById("headerBatFill").style.width = `${pct}%`;
    document.getElementById("headerConnText").textContent = dev.connection;

    document.getElementById("homeTileName").textContent = dev.name.toUpperCase();
    document.getElementById("homeTileBat").textContent = `${pct}%${chgSuffix}`;
    const prof = getActiveProfile();
    document.getElementById("homeTileSub").textContent =
      `${dev.connection} • ${dev.current_dpi} DPI • ${prof ? prof.name : "Default"}`;

    const modeStr = dev.smartshift && dev.smartshift.mode === 1 ? "Free-Spin Mode" : "Ratchet Mode";
    document.getElementById("dpiBigCaption").textContent = `${dev.current_dpi} DPI`;
    document.getElementById("wheelModeCaption").textContent = `MagSpeed • ${modeStr}`;

    document.querySelectorAll(".host-card").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.host) === dev.current_host);
    });

    document.getElementById("hwMetaBox").innerHTML = [
      `Device: ${dev.name} (${dev.vid}:${dev.pid})`,
      `Protocol: HID++ ${dev.protocol_version} • Firmware: ${dev.firmware || "Standard"}`,
      `Node: ${dev.hidraw_path} • MAC: ${dev.uniq || "USB"} • uinput: ${s.uinput_available ? "OK" : "Error"}`,
    ].join("<br/>");

    const fl = document.getElementById("featuresList");
    fl.innerHTML = (dev.features || [])
      .map((f) => `<div class="feat-item"><span>${f.name}</span><span class="feat-id">${f.id}</span></div>`)
      .join("");
  }
}

function drawLeaderLines() {
  const stage = document.getElementById("mouseStageCenter");
  const svg = document.getElementById("calloutLinesSvg");
  if (!stage || !svg) return;

  const sRect = stage.getBoundingClientRect();
  if (sRect.width <= 0 || sRect.height <= 0) return;

  svg.setAttribute("viewBox", `0 0 ${sRect.width} ${sRect.height}`);
  svg.innerHTML = "";

  const callouts = state.view === "top" ? CALLOUTS_TOP : CALLOUTS_SIDE;
  callouts.forEach((c) => {
    const pin = stage.querySelector(`.pin-dot[data-cid="${c.cid}"]`);
    const pill = stage.querySelector(`.callout-pill[data-cid="${c.cid}"]`);
    if (!pin || !pill) return;

    const pRect = pin.getBoundingClientRect();
    const lRect = pill.getBoundingClientRect();

    const x1 = pRect.left + pRect.width / 2 - sRect.left;
    const y1 = pRect.top + pRect.height / 2 - sRect.top;
    const x2 = c.side === "left" ? lRect.right - sRect.left : lRect.left - sRect.left;
    const y2 = lRect.top + lRect.height / 2 - sRect.top;
    const elbowX = c.side === "left" ? x2 + 22 : x2 - 22;

    const isSel = c.cid === state.selectedCid;
    const poly = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    poly.setAttribute("points", `${x1.toFixed(1)},${y1.toFixed(1)} ${elbowX.toFixed(1)},${y2.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", isSel ? "#00f5d4" : "rgba(255,255,255,0.28)");
    poly.setAttribute("stroke-width", isSel ? "2" : "1.3");
    svg.appendChild(poly);
  });
}

function renderCallouts() {
  const prof = getActiveProfile();
  const photoBox = document.getElementById("mousePhotoBox");
  const pinsLayer = document.getElementById("pinsLayer");
  const pillsLayer = document.getElementById("pillsLayer");
  const img = document.getElementById("mousePhoto");

  const isTop = state.view === "top";
  photoBox.classList.toggle("view-top", isTop);
  photoBox.classList.toggle("view-side", !isTop);

  const targetSrc = isTop
    ? "../../assets/mx-master-3s-top.jpg"
    : "../../assets/mx-master-3s-side.jpg";
  if (img.getAttribute("src") !== targetSrc) {
    img.setAttribute("src", targetSrc);
  }

  const callouts = isTop ? CALLOUTS_TOP : CALLOUTS_SIDE;
  pinsLayer.innerHTML = "";
  pillsLayer.innerHTML = "";

  callouts.forEach((c) => {
    const isSel = c.cid === state.selectedCid;

    // Pin locked inside aspect-ratio-matched photoBox
    const pin = document.createElement("button");
    pin.className = `pin-dot ${isSel ? "selected" : ""}`;
    pin.dataset.cid = c.cid;
    pin.style.left = `${c.px}%`;
    pin.style.top = `${c.py}%`;
    pin.title = c.label;
    pin.addEventListener("click", () => selectButton(c.cid));
    pinsLayer.appendChild(pin);

    // Floating callout pill pinned neatly to left or right stage rail
    const pill = document.createElement("div");
    pill.className = `callout-pill ${isSel ? "selected" : ""}`;
    pill.dataset.cid = c.cid;
    if (c.side === "left") {
      pill.style.left = "10px";
    } else {
      pill.style.right = "10px";
    }
    pill.style.top = `${c.ly}%`;
    pill.innerHTML = `
      <div class="c-title">${c.label}</div>
      <div class="c-action">${summarizeAction(c.cid, prof)}</div>
    `;
    pill.addEventListener("click", () => selectButton(c.cid));
    pillsLayer.appendChild(pill);
  });

  requestAnimationFrame(drawLeaderLines);
}

function selectButton(cid) {
  stopRecording();
  state.selectedCid = cid;
  renderCallouts();
  loadButtonInspector();
}

function renderActionList() {
  const list = document.getElementById("actionList");
  const q = state.searchQuery.trim().toLowerCase();
  const curType = (state.draftButton && state.draftButton.type) || "Default";

  const filtered = ACTION_CATALOG.filter(
    (a) => !q || a.title.toLowerCase().includes(q) || a.sub.toLowerCase().includes(q)
  );

  list.innerHTML = filtered
    .map(
      (a) => `
      <button class="action-opt ${a.type === curType ? "active" : ""}" data-type="${a.type}">
        <div>
          <div class="action-opt-title">${a.title}</div>
          <div class="action-opt-sub">${a.sub}</div>
        </div>
        <span class="radio-dot"></span>
      </button>`
    )
    .join("");

  list.querySelectorAll(".action-opt").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const nextType = btn.dataset.type;
      state.draftButton.type = nextType;
      if (nextType === "Gestures" && !state.draftButton.gestures) {
        Object.assign(state.draftButton, JSON.parse(JSON.stringify(GESTURE_PRESETS.workspaces)));
        state.draftButton.threshold = 50;
      } else if (nextType === "DPIShift" && !state.draftButton.shift_dpi) {
        state.draftButton.shift_dpi = 400;
      } else if (nextType === "SmartAction" && !state.draftButton.smart_action_id) {
        const firstSa = (state.config.smart_actions || [])[0];
        if (firstSa) state.draftButton.smart_action_id = firstSa.id;
      } else if (nextType === "Keypress" && (!state.draftButton.keys || !state.draftButton.keys.length)) {
        state.draftButton.keys = ["KEY_LEFTCTRL", "KEY_C"];
      }
      renderActionList();
      updateSubEditors();
      // Auto-apply immediately like authentic Logi Options+
      await autoCommitCurrentButton();
    });
  });
}

function renderKeyChips(containerId, keys, onRemoveIdx = null) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!keys || !keys.length) {
    el.innerHTML = `<span class="muted" style="font-size:12px;">Tap + 1 Key, Record, or type below...</span>`;
    return;
  }
  el.innerHTML = keys
    .map(
      (k, i) =>
        `<span class="key-chip">${prettyKey(k)}${
          onRemoveIdx ? `<button class="chip-x" data-idx="${i}" title="Remove key">×</button>` : ""
        }</span>`
    )
    .join("");

  if (onRemoveIdx) {
    el.querySelectorAll(".chip-x").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        onRemoveIdx(Number(btn.dataset.idx));
      });
    });
  }
}

function syncMainModifierPills() {
  const keys = (state.draftButton && state.draftButton.keys) || [];
  document.querySelectorAll("#mainModToggles .mod-pill").forEach((btn) => {
    const mod = btn.dataset.mod;
    btn.classList.toggle("active", keys.includes(mod));
  });
}

function renderMainShortcutEditor() {
  const keys = normalizeKeyOrder((state.draftButton && state.draftButton.keys) || []);
  state.draftButton.keys = keys;
  renderKeyChips("mainKeyChips", keys, async (rmIdx) => {
    state.draftButton.keys.splice(rmIdx, 1);
    renderMainShortcutEditor();
    await autoCommitCurrentButton();
  });
  syncMainModifierPills();
}

function getSlotObject(dir) {
  if (!state.draftButton) return { type: "Keypress", keys: [] };
  if (dir === "Click") {
    state.draftButton.click = state.draftButton.click || { type: "Keypress", keys: [] };
    return state.draftButton.click;
  }
  state.draftButton.gestures = state.draftButton.gestures || {};
  state.draftButton.gestures[dir] = state.draftButton.gestures[dir] || { type: "Keypress", keys: [] };
  return state.draftButton.gestures[dir];
}

function renderSlotComposer() {
  const box = document.getElementById("slotComposerBox");
  const dir = state.activeGestureSlot;
  if (!dir || !state.draftButton || state.draftButton.type !== "Gestures") {
    box.classList.add("hidden");
    return;
  }
  box.classList.remove("hidden");
  document.getElementById("slotComposerTitle").textContent = `EDIT ${dir.toUpperCase()}`;
  const slot = getSlotObject(dir);
  const keys = slot.type === "Keypress" ? normalizeKeyOrder(slot.keys || []) : [];
  if (slot.type === "Keypress") slot.keys = keys;

  if (slot.type !== "Keypress") {
    document.getElementById("slotKeyChips").innerHTML = `<span class="key-chip">${summarizeGestureSlot(slot)}</span>`;
  } else {
    renderKeyChips("slotKeyChips", keys, async (rmIdx) => {
      slot.keys.splice(rmIdx, 1);
      updateSubEditors();
      await autoCommitCurrentButton();
    });
  }
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function loadButtonInspector() {
  const prof = getActiveProfile();
  if (!prof) return;
  const cid = state.selectedCid;

  const isThumb = cid === "THUMB_WHEEL";
  document.getElementById("standardButtonDrawer").classList.toggle("hidden", isThumb);
  document.getElementById("thumbWheelDrawer").classList.toggle("hidden", !isThumb);

  if (isThumb) {
    document.getElementById("inspCid").textContent = "HORIZONTAL WHEEL • 0x2150";
    document.getElementById("inspTitle").textContent = "Thumb wheel";
    state.draftThumbwheel = JSON.parse(
      JSON.stringify(
        prof.thumbwheel || {
          mode: "default",
          invert: false,
          threshold: 15,
          left_keys: ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_TAB"],
          right_keys: ["KEY_LEFTCTRL", "KEY_TAB"],
        }
      )
    );
    updateThumbWheelDrawer();
    return;
  }

  const raw = (prof.buttons && prof.buttons[cid]) || { type: "Default" };
  state.draftButton = JSON.parse(JSON.stringify(raw));

  document.getElementById("inspCid").textContent = `BUTTON • ${cid}`;
  document.getElementById("inspTitle").textContent = BUTTON_META[cid] || raw.label || cid;
  renderActionList();
  updateSubEditors();
}

function updateThumbWheelDrawer() {
  const tw = state.draftThumbwheel;
  if (!tw) return;
  document.getElementById("drawerTwModeSelect").value = tw.mode || "default";
  document.getElementById("drawerTwInvertToggle").checked = Boolean(tw.invert);
  const isCustom = tw.mode === "custom";
  document.getElementById("edTwCustom").classList.toggle("hidden", !isCustom);
  if (isCustom) {
    document.getElementById("twKeys-Left").textContent = (tw.left_keys || []).map(prettyKey).join(" + ") || "—";
    document.getElementById("twKeys-Right").textContent = (tw.right_keys || []).map(prettyKey).join(" + ") || "—";
  }
}

function updateSubEditors() {
  const type = (state.draftButton && state.draftButton.type) || "Default";
  document.getElementById("edKeypress").classList.toggle("hidden", type !== "Keypress");
  document.getElementById("edGestures").classList.toggle("hidden", type !== "Gestures");
  document.getElementById("edSmartAction").classList.toggle("hidden", type !== "SmartAction");
  document.getElementById("edDPIShift").classList.toggle("hidden", type !== "DPIShift");
  document.getElementById("edChangeHost").classList.toggle("hidden", type !== "ChangeHost");
  document.getElementById("edCommand").classList.toggle("hidden", type !== "Command");

  const hasSub = ["Keypress", "Gestures", "SmartAction", "DPIShift", "ChangeHost", "Command"].includes(type);
  document.getElementById("drawerConfig").classList.toggle("hidden", !hasSub);

  if (type === "Keypress") {
    renderMainShortcutEditor();
  } else if (type === "Gestures") {
    const thresh = state.draftButton.threshold || 50;
    document.getElementById("gestureThreshSlider").value = thresh;
    document.getElementById("gestureThreshVal").textContent = `${thresh} px`;
    document.getElementById("gestureModeSelect").value = state.draftButton.mode || "OnRelease";
    ["Click", "Up", "Down", "Left", "Right"].forEach((d) => {
      const target =
        d === "Click"
          ? state.draftButton.click
          : state.draftButton.gestures && state.draftButton.gestures[d];
      document.getElementById(`gKeys-${d}`).textContent = summarizeGestureSlot(target);
    });
    renderSlotComposer();
  } else if (type === "SmartAction") {
    const sel = document.getElementById("smartActionSelect");
    const actions = (state.config && state.config.smart_actions) || [];
    sel.innerHTML = actions
      .map((s) => `<option value="${s.id}" ${s.id === state.draftButton.smart_action_id ? "selected" : ""}>⚡ ${s.name}</option>`)
      .join("");
  } else if (type === "DPIShift") {
    const sd = state.draftButton.shift_dpi || 400;
    document.getElementById("dpiShiftSlider").value = sd;
    document.getElementById("dpiShiftVal").textContent = `${sd} DPI`;
  } else if (type === "ChangeHost") {
    document.getElementById("changeHostSelect").value = String(state.draftButton.host || 0);
  } else if (type === "Command") {
    document.getElementById("commandInput").value = state.draftButton.command || "";
  }
}

function renderPointAndScroll() {
  const prof = getActiveProfile();
  if (!prof) return;

  document.getElementById("dpiSlider").value = prof.dpi || 1600;
  document.getElementById("dpiDisplay").textContent = `${prof.dpi || 1600} DPI`;
  document.getElementById("dpiBigCaption").textContent = `${prof.dpi || 1600} DPI`;

  const ss = prof.smartshift || { enabled: true, threshold: 15, fixed_mode: 2 };
  const ssOn = Boolean(ss.enabled);
  document.getElementById("smartshiftToggle").checked = ssOn;
  document.getElementById("ssThreshSlider").value = ss.threshold || 15;
  document.getElementById("ssThreshVal").textContent = String(ss.threshold || 15);
  document.getElementById("ssSensitivityRow").classList.toggle("hidden", !ssOn);
  document.getElementById("fixedWheelModeRow").classList.toggle("hidden", ssOn);
  document.getElementById("fixedWheelModeSelect").value = String(ss.fixed_mode || 2);

  const hr = prof.hires_scroll || { hires: true, invert: false };
  document.getElementById("hiresToggle").checked = Boolean(hr.hires);
  document.getElementById("hiresInvertToggle").checked = Boolean(hr.invert);

  const tw = prof.thumbwheel || { mode: "default", invert: false };
  document.getElementById("thumbwheelModeSelect").value = tw.mode || "default";
  document.getElementById("twInvertToggle").checked = Boolean(tw.invert);
}

// --- Smart Actions Builder UI ---
function renderSmartActionsTab() {
  if (!state.config) return;
  const list = state.config.smart_actions || [];
  if (!state.selectedSaId && list.length) {
    state.selectedSaId = list[0].id;
    state.draftSa = JSON.parse(JSON.stringify(list[0]));
  } else if (state.selectedSaId) {
    const found = list.find((s) => s.id === state.selectedSaId);
    if (found && !state.draftSa) {
      state.draftSa = JSON.parse(JSON.stringify(found));
    }
  }

  const host = document.getElementById("saCardsList");
  host.innerHTML = list
    .map(
      (sa) => `
      <div class="sa-card ${sa.id === state.selectedSaId ? "selected" : ""}" data-id="${sa.id}">
        <div class="row-between">
          <strong>⚡ ${sa.name}</strong>
          <button class="btn-ghost-xs sa-quick-run" data-id="${sa.id}" title="Test Run">▶ Run</button>
        </div>
        <div class="muted" style="font-size:12px;">${sa.description || ""}</div>
        <div class="sa-card-steps">${(sa.steps || []).length} step(s)</div>
      </div>`
    )
    .join("");

  host.querySelectorAll(".sa-card").forEach((card) => {
    card.addEventListener("click", (e) => {
      if (e.target.closest(".sa-quick-run")) return;
      const found = list.find((s) => s.id === card.dataset.id);
      if (found) {
        state.selectedSaId = found.id;
        state.draftSa = JSON.parse(JSON.stringify(found));
        renderSmartActionsTab();
      }
    });
  });

  host.querySelectorAll(".sa-quick-run").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      await apiPost(`/api/smart-actions/${btn.dataset.id}/run`);
    });
  });

  renderSmartActionEditor();
}

function renderSmartActionEditor() {
  const sa = state.draftSa;
  const pane = document.getElementById("saEditorPane");
  if (!sa) {
    pane.classList.add("hidden");
    return;
  }
  pane.classList.remove("hidden");
  document.getElementById("saNameInput").value = sa.name || "";
  document.getElementById("saDescInput").value = sa.description || "";

  const stepsHost = document.getElementById("saStepsList");
  stepsHost.innerHTML = (sa.steps || [])
    .map((st, idx) => {
      let bodyHtml = "";
      if (st.type === "keypress") {
        const ktxt = (st.keys || []).map(prettyKey).join(" + ") || "No keys yet";
        bodyHtml = `
          <div class="row-between">
            <span class="mono-val">${ktxt}</span>
            <div style="display:flex;gap:4px;">
              <button class="btn-ghost-xs sa-step-one" data-idx="${idx}" title="Tap keys one by one">+ 1 Key</button>
              <button class="btn-ghost-xs sa-rec-step" data-idx="${idx}">Record</button>
              <button class="btn-ghost-xs sa-clr-step" data-idx="${idx}">Clear</button>
            </div>
          </div>
          <div class="manual-key-row" style="margin-top:4px;">
            <input type="text" class="logi-input sa-manual-key" data-idx="${idx}" placeholder="Or type e.g. alt+tab + Enter" />
          </div>`;
      } else if (st.type === "text") {
        bodyHtml = `<input type="text" class="logi-input sa-step-input" data-idx="${idx}" data-field="text" value="${(st.text || "").replace(/"/g, "&quot;")}" placeholder="Text to type..." />`;
      } else if (st.type === "delay") {
        bodyHtml = `<input type="number" class="logi-input sa-step-input" data-idx="${idx}" data-field="ms" value="${st.ms || 100}" min="10" max="10000" placeholder="Delay in ms" />`;
      } else if (st.type === "command") {
        bodyHtml = `<input type="text" class="logi-input sa-step-input" data-idx="${idx}" data-field="command" value="${(st.command || "").replace(/"/g, "&quot;")}" placeholder="Shell command..." />`;
      }
      return `
        <div class="sa-step-item" data-step-idx="${idx}">
          <div class="sa-step-head">
            <span>${idx + 1}. ${st.type}</span>
            <button class="btn-ghost-xs sa-del-step" data-idx="${idx}">✕</button>
          </div>
          ${bodyHtml}
        </div>`;
    })
    .join("");

  stepsHost.querySelectorAll(".sa-del-step").forEach((btn) => {
    btn.addEventListener("click", () => {
      sa.steps.splice(Number(btn.dataset.idx), 1);
      renderSmartActionEditor();
    });
  });

  stepsHost.querySelectorAll(".sa-rec-step").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.textContent = "Press...";
      startRecording(`saStep:${btn.dataset.idx}`, "chord");
    });
  });

  stepsHost.querySelectorAll(".sa-step-one").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = `saStep:${btn.dataset.idx}`;
      if (state.recordingTarget === target && state.recordingMode === "step") {
        stopRecording();
        renderSmartActionEditor();
      } else {
        btn.textContent = "Tap keys (Done)";
        btn.classList.add("active-step");
        startRecording(target, "step");
      }
    });
  });

  stepsHost.querySelectorAll(".sa-clr-step").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.idx);
      sa.steps[idx].keys = [];
      renderSmartActionEditor();
    });
  });

  stepsHost.querySelectorAll(".sa-manual-key").forEach((inp) => {
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const idx = Number(inp.dataset.idx);
        const parsed = parseManualCombo(inp.value);
        if (parsed.length) {
          const base = sa.steps[idx].keys || [];
          sa.steps[idx].keys = normalizeKeyOrder([...base, ...parsed]);
          renderSmartActionEditor();
        }
      }
    });
  });

  stepsHost.querySelectorAll(".sa-step-input").forEach((inp) => {
    inp.addEventListener("input", () => {
      const idx = Number(inp.dataset.idx);
      const field = inp.dataset.field;
      sa.steps[idx][field] = field === "ms" ? Number(inp.value) : inp.value;
    });
  });
}

function renderProfiles() {
  if (!state.config) return;
  const select = document.getElementById("profileSelect");
  const grid = document.getElementById("profilesGrid");
  const activeId = state.config.active_profile_id;

  select.innerHTML = state.config.profiles
    .map((p) => `<option value="${p.id}" ${p.id === activeId ? "selected" : ""}>${p.name}</option>`)
    .join("");

  grid.innerHTML = state.config.profiles
    .map((p) => {
      const apps = (p.app_matches || []).join(", ");
      return `
      <div class="profile-card ${p.id === activeId ? "active" : ""}">
        <div class="row-between">
          <strong>${p.name}</strong>
          ${p.id === activeId ? `<span class="mono-val">ACTIVE</span>` : ""}
        </div>
        <div class="muted" style="font-size:12px;">${p.description || "Custom workflow profile"}</div>
        <div class="muted" style="font-size:11.5px;">DPI: ${p.dpi} • Wheel: ${THUMBWHEEL_LABELS[(p.thumbwheel && p.thumbwheel.mode) || "default"]}</div>
        ${
          p.id !== "default"
            ? `<div style="margin-top:4px;">
                 <div class="sub-label" style="margin-bottom:3px;">AUTO-MATCH APPS</div>
                 <input type="text" class="logi-input prof-apps-input" data-id="${p.id}" style="font-size:11.5px;padding:6px 8px;" value="${apps}" placeholder="e.g. code, kitty, kicad" />
               </div>`
            : `<div class="muted" style="font-size:11px;margin-top:4px;">Fallback profile for all unmatched apps</div>`
        }
        <div class="profile-actions">
          <button class="btn-outline btn-xs activate-prof-btn" data-id="${p.id}" ${p.id === activeId ? "disabled" : ""}>
            ${p.id === activeId ? "Active" : "Activate"}
          </button>
          <button class="btn-outline btn-xs clone-prof-btn" data-id="${p.id}" data-name="${p.name}">Duplicate</button>
          ${
            p.id !== "default" && state.config.profiles.length > 1
              ? `<button class="btn-danger-xs delete-prof-btn" data-id="${p.id}">Delete</button>`
              : ""
          }
        </div>
      </div>`;
    })
    .join("");

  grid.querySelectorAll(".activate-prof-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiPost(`/api/profiles/${btn.dataset.id}/activate`);
      await loadAll();
      window.logiBridge && window.logiBridge.refreshTray();
    });
  });

  grid.querySelectorAll(".clone-prof-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiPost("/api/profiles", { name: `${btn.dataset.name} Copy`, clone_from: btn.dataset.id });
      await loadAll();
      window.logiBridge && window.logiBridge.refreshTray();
    });
  });

  grid.querySelectorAll(".prof-apps-input").forEach((inp) => {
    inp.addEventListener("change", async () => {
      const matches = inp.value
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
      await apiPost(`/api/profiles/${inp.dataset.id}`, { app_matches: matches });
      await loadAll();
    });
  });

  grid.querySelectorAll(".delete-prof-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiDelete(`/api/profiles/${btn.dataset.id}`);
      await loadAll();
      window.logiBridge && window.logiBridge.refreshTray();
    });
  });
}

function appendLogLine(entry) {
  const el = document.getElementById("eventLog");
  const line = document.createElement("div");
  line.className = "log-line";
  const ts = entry.ts || new Date().toTimeString().slice(0, 8);
  const detail = typeof entry.data === "string" ? entry.data : JSON.stringify(entry.data || {});
  line.innerHTML = `<span class="ts">${ts}</span><span class="tag">[${entry.type}]</span>${detail}`;
  el.appendChild(line);
  if (el.children.length > 140) el.removeChild(el.firstChild);
  el.scrollTop = el.scrollHeight;
}

async function refreshStatusOnly() {
  try {
    const [status, config] = await Promise.all([apiGet("/api/status"), apiGet("/api/config")]);
    state.status = status;
    state.config = config;
    renderStatus();
    renderPointAndScroll();
    renderCallouts();
  } catch {}
}

async function loadAll() {
  try {
    // Load config first so UI buttons, callouts, and inspector render instantaneously (<2ms)
    const config = await apiGet("/api/config");
    state.config = config;
    renderProfiles();
    renderCallouts();
    loadButtonInspector();
    renderPointAndScroll();
    renderSmartActionsTab();

    const [status, logsResp, flowStatus] = await Promise.all([
      apiGet("/api/status"),
      apiGet("/api/logs").catch(() => ({ logs: [] })),
      apiGet("/api/flow/status").catch(() => null),
    ]);
    state.status = status;
    if (flowStatus) {
      state.flow = flowStatus;
      renderFlowTab();
    }
    renderStatus();
    const logEl = document.getElementById("eventLog");
    if (logEl && logEl.children.length === 0 && logsResp && Array.isArray(logsResp.logs)) {
      logsResp.logs.forEach((entry) => appendLogLine(entry));
    }
  } catch (err) {
    console.error("Failed to connect to daemon:", err);
  }
}

function connectSSE() {
  const es = new EventSource(`${API}/api/events`);
  es.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      const payload = msg.data || {};
      if (msg.type === "status") {
        state.status = payload && payload.daemon_running !== undefined ? payload : (payload && payload.data) || payload;
        renderStatus();
        return;
      }
      if (msg.type === "osd") return;

      if (msg.type === "button_down" && payload.data) {
        const cid = payload.data.cid;
        const pin = document.querySelector(`.pin-dot[data-cid="${cid}"]`);
        if (pin) pin.classList.add("pressed");
        document.getElementById("liveFeedbackText").textContent = `Pressed ${BUTTON_META[cid] || cid}`;
      }
      if (msg.type === "button_up" && payload.data) {
        const cid = payload.data.cid;
        const pin = document.querySelector(`.pin-dot[data-cid="${cid}"]`);
        if (pin) pin.classList.remove("pressed");
      }
      if (msg.type === "gesture" && payload.data) {
        document.getElementById("liveFeedbackText").textContent = `Gesture triggered: ${payload.data.direction}`;
      }
      if (msg.type === "action" && payload.data) {
        document.getElementById("liveFeedbackText").textContent = `Executed [${payload.data.source}]: ${payload.data.detail || payload.data.type}`;
        if (payload.data.type === "CycleDPI" || payload.data.type === "ToggleSmartShift") {
          refreshStatusOnly();
        }
      }
      if (msg.type === "flow_switch" && payload.data) {
        document.getElementById("liveFeedbackText").textContent = `Flow switched -> Channel ${payload.data.channel}`;
      }
      if (msg.type === "flow_updated") {
        apiGet("/api/flow/status").then((fs) => {
          state.flow = fs;
          renderFlowTab();
        }).catch(() => {});
      }
      if (["device_connected", "device_disconnected", "profile_changed"].includes(msg.type)) {
        loadAll();
      }
      appendLogLine(payload.type ? payload : { type: msg.type, data: payload });
    } catch {}
  };
  es.onerror = () => {
    es.close();
    setTimeout(connectSSE, 2500);
  };
}

function startRecording(target, mode = "chord") {
  stopRecording(false);
  state.recordingTarget = target;
  state.recordingMode = mode;
  state.recordedKeys.clear();

  if (target === "main") {
    document.getElementById("mainKeyRecorder").classList.add("recording");
    if (mode === "step") {
      const sb = document.getElementById("stepMainKeyBtn");
      sb.textContent = "Done";
      sb.classList.add("active-step");
    } else {
      document.getElementById("recordMainKeyBtn").textContent = "Press...";
    }
  } else if (["Click", "Up", "Down", "Left", "Right"].includes(target)) {
    state.activeGestureSlot = target;
    renderSlotComposer();
    const row = document.querySelector(`.g-row[data-dir="${target}"]`);
    if (row) row.classList.add("recording");
    const sb = document.getElementById("slotStepBtn");
    if (mode === "step") {
      sb.textContent = "Tap... (Done)";
      sb.classList.add("active-step");
    }
  } else {
    const row = document.querySelector(`.g-row[data-dir="${target}"]`);
    if (row) row.classList.add("recording");
    if (target === "TwLeft" && mode === "step") {
      const b = document.getElementById("stepTwLeftBtn");
      b.textContent = "Done";
      b.classList.add("active-step");
    } else if (target === "TwRight" && mode === "step") {
      const b = document.getElementById("stepTwRightBtn");
      b.textContent = "Done";
      b.classList.add("active-step");
    }
  }
}

function stopRecording(closeSlot = false) {
  state.recordingTarget = null;
  state.recordingMode = "chord";
  state.recordedKeys.clear();
  if (closeSlot) {
    state.activeGestureSlot = null;
  }
  document.getElementById("mainKeyRecorder").classList.remove("recording");
  document.getElementById("recordMainKeyBtn").textContent = "Record";
  const sb = document.getElementById("stepMainKeyBtn");
  sb.textContent = "+ 1 Key";
  sb.classList.remove("active-step");

  for (const id of ["slotStepBtn", "stepTwLeftBtn", "stepTwRightBtn"]) {
    const el = document.getElementById(id);
    if (el) {
      el.textContent = "+ 1 Key";
      el.classList.remove("active-step");
    }
  }
  document.querySelectorAll(".g-row").forEach((r) => r.classList.remove("recording"));
  if (closeSlot) {
    document.getElementById("slotComposerBox").classList.add("hidden");
  }
}

function setupListeners() {
  // Recompute SVG leader lines whenever stage resizes or image loads
  const stageEl = document.getElementById("mouseStageCenter");
  const photoEl = document.getElementById("mousePhoto");
  photoEl.addEventListener("load", () => requestAnimationFrame(drawLeaderLines));
  if (window.ResizeObserver && stageEl) {
    new ResizeObserver(() => requestAnimationFrame(drawLeaderLines)).observe(stageEl);
  }
  window.addEventListener("resize", () => requestAnimationFrame(drawLeaderLines));

  // Window controls
  document.getElementById("winMinBtn").addEventListener("click", () => window.logiBridge && window.logiBridge.minimize());
  document.getElementById("winMaxBtn").addEventListener("click", () => window.logiBridge && window.logiBridge.maximize());
  document.getElementById("winCloseBtn").addEventListener("click", () => window.logiBridge && window.logiBridge.close());

  // Home <-> Device screen
  document.getElementById("backToHomeBtn").addEventListener("click", () => setScreen("home"));
  document.getElementById("homeDeviceCard").addEventListener("click", () => setScreen("device"));
  document.getElementById("addDeviceTile").addEventListener("click", async () => {
    await apiPost("/api/device/rescan");
    await loadAll();
  });
  document.getElementById("homeRescanBtn").addEventListener("click", async () => {
    await apiPost("/api/device/rescan");
    await loadAll();
  });

  // Left rail navigation
  document.querySelectorAll(".rail-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // Top / Side photo toggle
  document.getElementById("viewTopBtn").addEventListener("click", () => {
    state.view = "top";
    document.getElementById("viewTopBtn").classList.add("active");
    document.getElementById("viewSideBtn").classList.remove("active");
    renderCallouts();
  });
  document.getElementById("viewSideBtn").addEventListener("click", () => {
    state.view = "side";
    document.getElementById("viewSideBtn").classList.add("active");
    document.getElementById("viewTopBtn").classList.remove("active");
    renderCallouts();
  });

  // Search actions
  document.getElementById("actionSearchInput").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    renderActionList();
  });

  // Special / Media / Mouse key picker (Appends to existing modifiers & Auto-commits!)
  document.getElementById("specialKeySelect").addEventListener("change", async (e) => {
    const val = e.target.value;
    if (!val) return;
    const cur = (state.draftButton && state.draftButton.keys) || [];
    state.draftButton.keys = normalizeKeyOrder([...cur, val]);
    renderMainShortcutEditor();
    e.target.value = "";
    await autoCommitCurrentButton();
  });

  // Clear all main keys
  document.getElementById("clearMainKeysBtn").addEventListener("click", async () => {
    stopRecording();
    state.draftButton.keys = [];
    renderMainShortcutEditor();
    await autoCommitCurrentButton();
  });

  // Toggleable modifier pills (Ctrl / Shift / Alt / Super)
  document.querySelectorAll("#mainModToggles .mod-pill").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mod = btn.dataset.mod;
      const cur = (state.draftButton && state.draftButton.keys) || [];
      if (cur.includes(mod)) {
        state.draftButton.keys = cur.filter((k) => k !== mod);
      } else {
        state.draftButton.keys = normalizeKeyOrder([...cur, mod]);
      }
      renderMainShortcutEditor();
      await autoCommitCurrentButton();
    });
  });

  // Manual text input for main shortcut (e.g. "t" or "ctrl+alt+t")
  async function applyManualMainKeys() {
    const inp = document.getElementById("manualKeyInput");
    const parsed = parseManualCombo(inp.value);
    if (!parsed.length) return;
    const cur = (state.draftButton && state.draftButton.keys) || [];
    state.draftButton.keys = normalizeKeyOrder([...cur, ...parsed]);
    inp.value = "";
    renderMainShortcutEditor();
    await autoCommitCurrentButton();
  }
  document.getElementById("addManualKeyBtn").addEventListener("click", applyManualMainKeys);
  document.getElementById("manualKeyInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      applyManualMainKeys();
    }
  });

  // Step-by-step (+ 1 Key) button for main shortcut
  document.getElementById("stepMainKeyBtn").addEventListener("click", () => {
    if (state.recordingTarget === "main" && state.recordingMode === "step") {
      stopRecording();
    } else {
      startRecording("main", "step");
    }
  });

  // Gesture Slot Composer buttons (+ 1 Key, Clear, Done, Manual text, Special dropdown)
  document.getElementById("slotStepBtn").addEventListener("click", () => {
    if (!state.activeGestureSlot) return;
    if (state.recordingTarget === state.activeGestureSlot && state.recordingMode === "step") {
      stopRecording(false);
    } else {
      startRecording(state.activeGestureSlot, "step");
    }
  });

  document.getElementById("slotClearBtn").addEventListener("click", async () => {
    if (!state.activeGestureSlot) return;
    const slot = getSlotObject(state.activeGestureSlot);
    slot.type = "Keypress";
    slot.keys = [];
    updateSubEditors();
    await autoCommitCurrentButton();
  });

  document.getElementById("slotDoneBtn").addEventListener("click", () => {
    stopRecording(true);
  });

  async function applyManualSlotKeys() {
    if (!state.activeGestureSlot) return;
    const inp = document.getElementById("slotManualInput");
    const parsed = parseManualCombo(inp.value);
    if (!parsed.length) return;
    const slot = getSlotObject(state.activeGestureSlot);
    const base = slot.type === "Keypress" ? slot.keys || [] : [];
    slot.type = "Keypress";
    slot.keys = normalizeKeyOrder([...base, ...parsed]);
    inp.value = "";
    updateSubEditors();
    await autoCommitCurrentButton();
  }
  document.getElementById("slotAddManualBtn").addEventListener("click", applyManualSlotKeys);
  document.getElementById("slotManualInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      applyManualSlotKeys();
    }
  });

  // Gesture special picker (Appends key or sets wheel action for Click/Up/Down/Left/Right)
  document.getElementById("gestureSpecialSelect").addEventListener("change", async (e) => {
    const val = e.target.value;
    const target = state.activeGestureSlot || state.recordingTarget;
    if (!val || !target) return;
    e.target.value = "";

    let slotObj = getSlotObject(target);
    if (val.startsWith("ACTION:")) {
      slotObj = { type: val.slice(7) };
    } else if (val === "KEY:None") {
      slotObj = { type: "None" };
    } else if (val.startsWith("KEY:")) {
      const k = val.slice(4);
      const base = slotObj.type === "Keypress" ? slotObj.keys || [] : [];
      slotObj = { type: "Keypress", keys: normalizeKeyOrder([...base, k]) };
    }

    if (target === "Click") {
      state.draftButton.click = slotObj;
    } else {
      state.draftButton.gestures = state.draftButton.gestures || {};
      state.draftButton.gestures[target] = slotObj;
    }
    updateSubEditors();
    await autoCommitCurrentButton();
  });

  // Quick shortcut chips (Auto-commits!)
  document.querySelectorAll("#edKeypress .q-chip").forEach((btn) => {
    btn.addEventListener("click", async () => {
      state.draftButton.keys = normalizeKeyOrder(btn.dataset.keys.split(","));
      renderMainShortcutEditor();
      await autoCommitCurrentButton();
    });
  });

  // Gesture presets & mode (Auto-commits!)
  document.querySelectorAll(".g-preset").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const preset = GESTURE_PRESETS[btn.dataset.preset];
      if (!preset) return;
      Object.assign(state.draftButton, JSON.parse(JSON.stringify(preset)));
      updateSubEditors();
      await autoCommitCurrentButton();
    });
  });

  document.getElementById("gestureModeSelect").addEventListener("change", async (e) => {
    state.draftButton.mode = e.target.value;
    await autoCommitCurrentButton();
  });

  document.getElementById("gestureThreshSlider").addEventListener("input", (e) => {
    state.draftButton.threshold = Number(e.target.value);
    document.getElementById("gestureThreshVal").textContent = `${e.target.value} px`;
  });
  document.getElementById("gestureThreshSlider").addEventListener("change", autoCommitCurrentButton);

  // Smart Action dropdown & jump button
  document.getElementById("smartActionSelect").addEventListener("change", async (e) => {
    state.draftButton.smart_action_id = e.target.value;
    await autoCommitCurrentButton();
  });
  document.getElementById("jumpToSmartActionsBtn").addEventListener("click", () => switchTab("smartactions"));

  // DPI Shift slider
  document.getElementById("dpiShiftSlider").addEventListener("input", (e) => {
    state.draftButton.shift_dpi = Number(e.target.value);
    document.getElementById("dpiShiftVal").textContent = `${e.target.value} DPI`;
  });
  document.getElementById("dpiShiftSlider").addEventListener("change", autoCommitCurrentButton);

  // ChangeHost & Command auto-commit
  document.getElementById("changeHostSelect").addEventListener("change", autoCommitCurrentButton);
  document.getElementById("commandInput").addEventListener("change", autoCommitCurrentButton);

  // Thumb Wheel Drawer controls
  document.getElementById("drawerTwModeSelect").addEventListener("change", async (e) => {
    state.draftThumbwheel.mode = e.target.value;
    updateThumbWheelDrawer();
    await autoCommitCurrentButton();
  });
  document.getElementById("drawerTwInvertToggle").addEventListener("change", async (e) => {
    state.draftThumbwheel.invert = e.target.checked;
    await autoCommitCurrentButton();
  });
  document.getElementById("recTwLeftBtn").addEventListener("click", () => startRecording("TwLeft", "chord"));
  document.getElementById("recTwRightBtn").addEventListener("click", () => startRecording("TwRight", "chord"));
  document.getElementById("stepTwLeftBtn").addEventListener("click", () => {
    if (state.recordingTarget === "TwLeft" && state.recordingMode === "step") stopRecording();
    else {
      state.draftThumbwheel.left_keys = [];
      updateThumbWheelDrawer();
      startRecording("TwLeft", "step");
    }
  });
  document.getElementById("stepTwRightBtn").addEventListener("click", () => {
    if (state.recordingTarget === "TwRight" && state.recordingMode === "step") stopRecording();
    else {
      state.draftThumbwheel.right_keys = [];
      updateThumbWheelDrawer();
      startRecording("TwRight", "step");
    }
  });

  async function applyTwManual(side) {
    const inp = document.getElementById(side === "left" ? "twLeftManualInput" : "twRightManualInput");
    const parsed = parseManualCombo(inp.value);
    if (!parsed.length) return;
    if (side === "left") state.draftThumbwheel.left_keys = parsed;
    else state.draftThumbwheel.right_keys = parsed;
    inp.value = "";
    updateThumbWheelDrawer();
    await autoCommitCurrentButton();
  }
  document.getElementById("twLeftAddBtn").addEventListener("click", () => applyTwManual("left"));
  document.getElementById("twRightAddBtn").addEventListener("click", () => applyTwManual("right"));
  document.getElementById("twLeftManualInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); applyTwManual("left"); }
  });
  document.getElementById("twRightManualInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); applyTwManual("right"); }
  });

  document.getElementById("recordMainKeyBtn").addEventListener("click", () => {
    if (state.recordingTarget === "main" && state.recordingMode === "chord") {
      stopRecording();
    } else {
      startRecording("main", "chord");
    }
  });
  document.querySelectorAll(".g-rec-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      startRecording(btn.dataset.dir, "step");
    });
  });

  // Explicit Apply Changes button (commits immediately as well)
  document.getElementById("saveButtonActionBtn").addEventListener("click", autoCommitCurrentButton);

  // Keyboard recorder handlers (supports both "chord" simultaneous mode and "step" 1-key-at-a-time mode!)
  window.addEventListener("keydown", (e) => {
    if (!state.recordingTarget) return;
    if (e.target && e.target.tagName === "INPUT") {
      return;
    }
    e.preventDefault();
    e.stopPropagation();
    const lk = domCodeToLinuxKey(e.code);
    if (lk) state.recordedKeys.add(lk);
  });

  window.addEventListener("keyup", async (e) => {
    if (!state.recordingTarget || state.recordedKeys.size === 0) return;
    if (e.target && e.target.tagName === "INPUT") {
      return;
    }
    e.preventDefault();
    const newKeys = Array.from(state.recordedKeys);
    const target = state.recordingTarget;
    const isStep = state.recordingMode === "step";
    state.recordedKeys.clear();

    if (!isStep) {
      stopRecording(false);
    }

    if (target === "main") {
      const base = isStep ? state.draftButton.keys || [] : [];
      state.draftButton.keys = normalizeKeyOrder([...base, ...newKeys]);
      renderMainShortcutEditor();
      await autoCommitCurrentButton();
    } else if (["Click", "Up", "Down", "Left", "Right"].includes(target)) {
      const slot = getSlotObject(target);
      const base = isStep && slot.type === "Keypress" ? slot.keys || [] : [];
      slot.type = "Keypress";
      slot.keys = normalizeKeyOrder([...base, ...newKeys]);
      updateSubEditors();
      await autoCommitCurrentButton();
    } else if (target === "TwLeft") {
      const base = isStep ? state.draftThumbwheel.left_keys || [] : [];
      state.draftThumbwheel.left_keys = normalizeKeyOrder([...base, ...newKeys]);
      updateThumbWheelDrawer();
      await autoCommitCurrentButton();
    } else if (target === "TwRight") {
      const base = isStep ? state.draftThumbwheel.right_keys || [] : [];
      state.draftThumbwheel.right_keys = normalizeKeyOrder([...base, ...newKeys]);
      updateThumbWheelDrawer();
      await autoCommitCurrentButton();
    } else if (target.startsWith("saStep:")) {
      const idx = Number(target.split(":")[1]);
      if (state.draftSa && state.draftSa.steps[idx]) {
        const base = isStep ? state.draftSa.steps[idx].keys || [] : [];
        state.draftSa.steps[idx].keys = normalizeKeyOrder([...base, ...newKeys]);
        renderSmartActionEditor();
      }
    }
  });

  // Point & Scroll controls
  let dpiTimer = null;
  document.getElementById("dpiSlider").addEventListener("input", (e) => {
    const val = Number(e.target.value);
    document.getElementById("dpiDisplay").textContent = `${val} DPI`;
    document.getElementById("dpiBigCaption").textContent = `${val} DPI`;
    clearTimeout(dpiTimer);
    dpiTimer = setTimeout(() => apiPost("/api/device/dpi", { dpi: val }), 110);
  });

  document.querySelectorAll(".dpi-preset").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const val = Number(btn.dataset.dpi);
      document.getElementById("dpiSlider").value = val;
      document.getElementById("dpiDisplay").textContent = `${val} DPI`;
      document.getElementById("dpiBigCaption").textContent = `${val} DPI`;
      await apiPost("/api/device/dpi", { dpi: val });
    });
  });

  async function saveScrollSettings() {
    const prof = getActiveProfile();
    if (!prof) return;
    const ssOn = document.getElementById("smartshiftToggle").checked;
    document.getElementById("ssSensitivityRow").classList.toggle("hidden", !ssOn);
    document.getElementById("fixedWheelModeRow").classList.toggle("hidden", ssOn);

    await apiPost(`/api/profiles/${prof.id}`, {
      smartshift: {
        enabled: ssOn,
        threshold: Number(document.getElementById("ssThreshSlider").value),
        torque: 25,
        fixed_mode: Number(document.getElementById("fixedWheelModeSelect").value),
      },
      hires_scroll: {
        hires: document.getElementById("hiresToggle").checked,
        invert: document.getElementById("hiresInvertToggle").checked,
      },
      thumbwheel: {
        ...(prof.thumbwheel || {}),
        mode: document.getElementById("thumbwheelModeSelect").value,
        invert: document.getElementById("twInvertToggle").checked,
      },
    });
    await refreshStatusOnly();
  }

  document.getElementById("smartshiftToggle").addEventListener("change", saveScrollSettings);
  document.getElementById("fixedWheelModeSelect").addEventListener("change", saveScrollSettings);
  document.getElementById("ssThreshSlider").addEventListener("input", (e) => {
    document.getElementById("ssThreshVal").textContent = e.target.value;
  });
  document.getElementById("ssThreshSlider").addEventListener("change", saveScrollSettings);
  document.getElementById("hiresToggle").addEventListener("change", saveScrollSettings);
  document.getElementById("hiresInvertToggle").addEventListener("change", saveScrollSettings);
  document.getElementById("thumbwheelModeSelect").addEventListener("change", saveScrollSettings);
  document.getElementById("twInvertToggle").addEventListener("change", saveScrollSettings);

  document.getElementById("toggleWheelModeBtn").addEventListener("click", async () => {
    const res = await apiPost("/api/device/toggle-smartshift");
    const modeStr = res.mode === 1 ? "Free-Spin Mode" : "Ratchet Mode";
    document.getElementById("wheelModeCaption").textContent = `MagSpeed • ${modeStr}`;
  });

  // Smart Actions Builder events
  document.getElementById("newSmartActionBtn").addEventListener("click", async () => {
    const created = await apiPost("/api/smart-actions", {
      name: "New Smart Action",
      description: "Custom multi-step sequence",
      steps: [{ type: "keypress", keys: ["KEY_LEFTCTRL", "KEY_C"] }],
    });
    state.selectedSaId = created.id;
    state.draftSa = JSON.parse(JSON.stringify(created));
    await loadAll();
  });

  document.querySelectorAll(".sa-add-step").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!state.draftSa) return;
      const stype = btn.dataset.stype;
      if (stype === "keypress") state.draftSa.steps.push({ type: "keypress", keys: [] });
      else if (stype === "text") state.draftSa.steps.push({ type: "text", text: "" });
      else if (stype === "delay") state.draftSa.steps.push({ type: "delay", ms: 100 });
      else if (stype === "command") state.draftSa.steps.push({ type: "command", command: "" });
      renderSmartActionEditor();
    });
  });

  document.getElementById("saveSmartActionBtn").addEventListener("click", async () => {
    if (!state.draftSa) return;
    state.draftSa.name = document.getElementById("saNameInput").value.trim() || "Smart Action";
    state.draftSa.description = document.getElementById("saDescInput").value.trim();
    await apiPost(`/api/smart-actions/${state.draftSa.id}`, state.draftSa);
    await loadAll();
  });

  document.getElementById("testSmartActionBtn").addEventListener("click", async () => {
    if (!state.draftSa) return;
    state.draftSa.name = document.getElementById("saNameInput").value.trim() || "Smart Action";
    state.draftSa.description = document.getElementById("saDescInput").value.trim();
    await apiPost(`/api/smart-actions/${state.draftSa.id}`, state.draftSa);
    await apiPost(`/api/smart-actions/${state.draftSa.id}/run`);
  });

  document.getElementById("deleteSmartActionBtn").addEventListener("click", async () => {
    if (!state.draftSa) return;
    await apiDelete(`/api/smart-actions/${state.draftSa.id}`);
    state.selectedSaId = null;
    state.draftSa = null;
    await loadAll();
  });

  // Per-App & Settings toggles
  async function pushSettings() {
    await apiPost("/api/settings", {
      auto_switch_app: document.getElementById("autoSwitchAppToggle").checked,
      osd_enabled: document.getElementById("osdEnabledToggle").checked,
      low_battery_notify: document.getElementById("lowBatNotifyToggle").checked,
    });
    await refreshStatusOnly();
  }
  document.getElementById("autoSwitchAppToggle").addEventListener("change", pushSettings);
  document.getElementById("osdEnabledToggle").addEventListener("change", pushSettings);
  document.getElementById("lowBatNotifyToggle").addEventListener("change", pushSettings);

  document.getElementById("enableWaylandBridgeBtn").addEventListener("click", async () => {
    const res = await apiPost("/api/gnome-extension/enable");
    document.getElementById("waylandBridgeStatus").textContent = res.message || "Installed extension files.";
  });

  // Backup Export / Import / logid.cfg
  document.getElementById("exportConfigBtn").addEventListener("click", async () => {
    const data = await apiGet("/api/config/export");
    if (window.logiBridge) {
      await window.logiBridge.saveTextFile("logi-options-linux-backup.json", JSON.stringify(data, null, 2));
    }
  });

  document.getElementById("importConfigBtn").addEventListener("click", async () => {
    if (!window.logiBridge) return;
    const res = await window.logiBridge.openJsonFile();
    if (!res.canceled && res.data) {
      await apiPost("/api/config/import", res.data);
      await loadAll();
    }
  });

  document.getElementById("exportLogidBtn").addEventListener("click", async () => {
    const res = await apiGet("/api/config/export-logid");
    if (window.logiBridge && res.logid_cfg) {
      await window.logiBridge.saveTextFile("logid.cfg", res.logid_cfg);
    }
  });

  // Profiles & Easy-Switch
  document.getElementById("profileSelect").addEventListener("change", async (e) => {
    await apiPost(`/api/profiles/${e.target.value}/activate`);
    await loadAll();
    window.logiBridge && window.logiBridge.refreshTray();
  });

  document.getElementById("createProfileBtn").addEventListener("click", async () => {
    const inp = document.getElementById("newProfileName");
    const name = inp.value.trim();
    if (!name) return;
    await apiPost("/api/profiles", { name });
    inp.value = "";
    await loadAll();
    window.logiBridge && window.logiBridge.refreshTray();
  });

  document.querySelectorAll(".host-card").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiPost("/api/device/switch-host", { host: Number(btn.dataset.host) });
    });
  });

  document.getElementById("rescanBtn").addEventListener("click", async () => {
    await apiPost("/api/device/rescan");
    await loadAll();
  });

  document.getElementById("clearLogsBtn").addEventListener("click", () => {
    document.getElementById("eventLog").innerHTML = "";
  });

  // Logitech Flow Tab Controls
  async function pushFlowConfig(partial = {}) {
    const payload = {
      enabled: document.getElementById("flowEnabledToggle").checked,
      edge: (state.flow && state.flow.edge) || "right",
      target_host: Number(document.getElementById("flowTargetHostSelect").value),
      dwell_ms: Number(document.getElementById("flowDwellSlider").value),
      require_ctrl: document.getElementById("flowRequireCtrlToggle").checked,
      sync_clipboard: document.getElementById("flowSyncClipToggle").checked,
      peer_host: document.getElementById("flowPeerHostInput").value.trim(),
      peer_port: Number(document.getElementById("flowPeerPortInput").value) || 47623,
      token: document.getElementById("flowTokenInput").value.trim(),
      ...partial,
    };
    const res = await apiPost("/api/flow/config", payload);
    if (res && res.status) {
      state.flow = res.status;
      renderFlowTab();
    }
  }

  document.getElementById("flowEnabledToggle").addEventListener("change", () => pushFlowConfig());
  document.getElementById("flowTargetHostSelect").addEventListener("change", () => pushFlowConfig());
  document.getElementById("flowRequireCtrlToggle").addEventListener("change", () => pushFlowConfig());
  document.getElementById("flowSyncClipToggle").addEventListener("change", () => pushFlowConfig());
  document.getElementById("flowDwellSlider").addEventListener("input", (e) => {
    document.getElementById("flowDwellVal").textContent = `${e.target.value} ms`;
  });
  document.getElementById("flowDwellSlider").addEventListener("change", () => pushFlowConfig());
  document.getElementById("flowSavePeerBtn").addEventListener("click", async () => {
    await pushFlowConfig();
    document.getElementById("flowPingStatus").textContent = "Status: Flow configuration saved.";
  });

  document.querySelectorAll(".flow-edge-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await pushFlowConfig({ edge: btn.dataset.edge });
    });
  });

  document.getElementById("flowPingBtn").addEventListener("click", async () => {
    await pushFlowConfig();
    const box = document.getElementById("flowPingStatus");
    box.textContent = "Status: pinging peer...";
    const res = await apiPost("/api/flow/ping");
    box.textContent = res.ok ? `Status: ✓ ${res.message}` : `Status: ✗ ${res.message}`;
    const sub = document.getElementById("flowPeerReachSub");
    if (sub) sub.textContent = res.ok ? "Reachable" : "Unreachable";
  });

  document.getElementById("flowSwitchNowBtn").addEventListener("click", async () => {
    const res = await apiPost("/api/flow/switch-now");
    document.getElementById("flowPingStatus").textContent = res.ok
      ? `Status: ✓ ${res.message}`
      : `Status: ✗ ${res.message || "Switch failed"}`;
  });

  document.getElementById("flowEnableBridgeBtn").addEventListener("click", async () => {
    const res = await apiPost("/api/gnome-extension/enable");
    document.getElementById("flowBridgeHint").textContent = res.message || "GNOME Wayland Bridge updated.";
  });

  document.getElementById("flowCopyTokenBtn").addEventListener("click", () => {
    const val = document.getElementById("flowTokenInput").value;
    if (navigator.clipboard && val) navigator.clipboard.writeText(val).catch(() => {});
    document.getElementById("flowCopyTokenBtn").textContent = "Copied";
    setTimeout(() => {
      document.getElementById("flowCopyTokenBtn").textContent = "Copy";
    }, 1200);
  });

  document.getElementById("flowCopyCmdBtn").addEventListener("click", () => {
    const cmd = document.getElementById("flowAgentCmd").textContent;
    if (navigator.clipboard && cmd) navigator.clipboard.writeText(cmd).catch(() => {});
    document.getElementById("flowCopyCmdBtn").textContent = "Copied!";
    setTimeout(() => {
      document.getElementById("flowCopyCmdBtn").textContent = "Copy Command";
    }, 1400);
  });

  if (window.logiBridge) {
    window.logiBridge.onRefreshUi(() => loadAll());
  }
}

function renderFlowTab() {
  const f = state.flow;
  if (!f) return;

  const opposite = { left: "right", right: "left", top: "bottom", bottom: "top" }[f.edge] || "left";
  document.getElementById("flowEnabledToggle").checked = !!f.enabled;
  const badge = document.getElementById("flowStateBadge");
  badge.textContent = f.enabled ? "ACTIVE" : "OFF";
  badge.style.color = f.enabled ? "var(--teal)" : "var(--muted)";

  document.querySelectorAll(".flow-edge-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.edge === f.edge);
  });

  const stage = document.getElementById("flowStage");
  stage.className = `flow-stage flow-layout-${f.edge || "right"}`;
  document.getElementById("flowArrowIndicator").textContent =
    f.edge === "top" || f.edge === "bottom" ? "⇅" : "⇄";

  document.getElementById("flowLocalHostName").textContent = f.hostname || "This Ubuntu PC";
  document.getElementById("flowTargetChanBadge").textContent = `PEER • CH ${(f.target_host ?? 1) + 1}`;
  document.getElementById("flowPeerTitle").textContent = f.peer_host ? `Peer (${f.peer_host})` : "Secondary Linux PC";
  document.getElementById("flowPeerReachSub").textContent = f.peer_reachable ? "Peer reachable" : "Click Test Ping to verify";

  document.getElementById("flowTargetHostSelect").value = String(f.target_host ?? 1);
  document.getElementById("flowDwellSlider").value = String(f.dwell_ms ?? 250);
  document.getElementById("flowDwellVal").textContent = `${f.dwell_ms ?? 250} ms`;
  document.getElementById("flowRequireCtrlToggle").checked = !!f.require_ctrl;
  document.getElementById("flowSyncClipToggle").checked = f.sync_clipboard !== false;

  const peerInp = document.getElementById("flowPeerHostInput");
  if (document.activeElement !== peerInp) peerInp.value = f.peer_host || "";
  const portInp = document.getElementById("flowPeerPortInput");
  if (document.activeElement !== portInp) portInp.value = String(f.peer_port || 47623);
  const tokInp = document.getElementById("flowTokenInput");
  if (document.activeElement !== tokInp) tokInp.value = f.token || "";

  const discList = document.getElementById("flowDiscoveredList");
  const peers = f.discovered_peers || [];
  if (!peers.length) {
    discList.textContent = "No LAN peers discovered yet (Tailscale peers can be entered directly above).";
  } else {
    discList.innerHTML = peers
      .map(
        (p) =>
          `<button class="flow-peer-chip" data-ip="${p.ip}" data-port="${p.port || 47623}">${p.hostname} (${p.ip})</button>`
      )
      .join("");
    discList.querySelectorAll(".flow-peer-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.getElementById("flowPeerHostInput").value = chip.dataset.ip;
        document.getElementById("flowPeerPortInput").value = chip.dataset.port;
      });
    });
  }

  const ctrlFlag = f.require_ctrl ? " --require-ctrl" : "";
  const localIp = f.local_ip || "127.0.0.1";
  const cmd = `cd ~/logipulse-flow-agent && python3 -m daemon.flow_agent --edge ${opposite} --target-host 0 --dwell-ms ${f.dwell_ms ?? 250}${ctrlFlag} --peer ${localIp} --port ${f.peer_port || 47623} --peer-port 47623 --token ${f.token || ""}`;
  document.getElementById("flowAgentCmd").textContent = cmd;
}

setScreen("device");
setupListeners();
loadAll();
connectSSE();
