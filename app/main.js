const { app, BrowserWindow, Tray, Menu, nativeImage, ipcMain, screen, dialog } = require("electron");
const path = require("path");
const fs = require("fs");
const http = require("http");
const zlib = require("zlib");
const { spawn } = require("child_process");

const API_BASE = "http://127.0.0.1:47621";
const PROJECT_ROOT = path.resolve(__dirname, "..");

let mainWindow = null;
let osdWindow = null;
let osdHideTimeout = null;
let tray = null;
let daemonProc = null;
let isQuitting = false;
let latestStatus = null;
let latestProfiles = [];
let sseReq = null;
let sseReconnectTimer = null;
const MAX_SSE_BUF_BYTES = 1024 * 1024; // 1 MB safety cap

// --- Pure-JS 32x32 PNG encoder for crisp Linux StatusNotifier/AppIndicator Tray Icon ---
const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(typeStr, dataBuf) {
  const typeBuf = Buffer.from(typeStr, "ascii");
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(dataBuf.length, 0);
  const crcInput = Buffer.concat([typeBuf, dataBuf]);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(crcInput), 0);
  return Buffer.concat([lenBuf, typeBuf, dataBuf, crcBuf]);
}

function encodeRGBAtoPNG(width, height, rgba) {
  const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const stride = width * 4;
  const raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    raw[y * (stride + 1)] = 0; // filter type 0
    rgba.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride);
  }
  const compressed = zlib.deflateSync(raw);
  return Buffer.concat([
    signature,
    pngChunk("IHDR", ihdr),
    pngChunk("IDAT", compressed),
    pngChunk("IEND", Buffer.alloc(0)),
  ]);
}

function createTrayIcon(batteryPct = null, connected = true) {
  const W = 32;
  const H = 32;
  const rgba = Buffer.alloc(W * H * 4, 0);

  const setPx = (x, y, r, g, b, a = 255) => {
    if (x < 0 || x >= W || y < 0 || y >= H) return;
    const idx = (y * W + x) * 4;
    rgba[idx] = r;
    rgba[idx + 1] = g;
    rgba[idx + 2] = b;
    rgba[idx + 3] = a;
  };

  // Rounded capsule mouse body: center x=15.5, y from 4..27, half-width=7.5
  const strokeColor = connected ? [0, 245, 212] : [140, 145, 155];
  for (let y = 3; y <= 28; y++) {
    for (let x = 7; x <= 24; x++) {
      // Capsule SDF
      const cx = 15.5;
      const cy = y < 11 ? 11 : y > 20 ? 20 : y;
      const dist = Math.hypot(x - cx, y - cy);
      if (dist <= 8.2 && dist >= 6.3) {
        setPx(x, y, strokeColor[0], strokeColor[1], strokeColor[2], 255);
      } else if (dist < 6.3) {
        setPx(x, y, 28, 30, 34, 220);
      }
    }
  }

  // Scroll wheel notch (top center)
  for (let y = 7; y <= 12; y++) {
    setPx(15, y, 255, 255, 255, 255);
    setPx(16, y, 255, 255, 255, 255);
  }

  // Battery level bar inside lower half of mouse (y = 21..23, x = 11..20)
  if (connected && batteryPct !== null) {
    const pct = Math.max(0, Math.min(100, Number(batteryPct)));
    const barColor = pct <= 15 ? [240, 93, 114] : pct <= 30 ? [245, 185, 66] : [0, 245, 212];
    const fillCols = Math.max(1, Math.round((pct / 100) * 10));
    for (let i = 0; i < 10; i++) {
      const c = i < fillCols ? barColor : [70, 74, 82];
      for (let y = 20; y <= 22; y++) {
        setPx(11 + i, y, c[0], c[1], c[2], 255);
      }
    }
  }

  const pngBuf = encodeRGBAtoPNG(W, H, rgba);
  return nativeImage.createFromBuffer(pngBuf);
}

function fetchJson(endpoint) {
  return new Promise((resolve) => {
    const req = http.get(`${API_BASE}${endpoint}`, { timeout: 1400 }, (res) => {
      let body = "";
      res.on("data", (chunk) => (body += chunk));
      res.on("end", () => {
        try {
          resolve(JSON.parse(body));
        } catch {
          resolve(null);
        }
      });
    });
    req.on("error", () => resolve(null));
    req.on("timeout", () => {
      req.destroy();
      resolve(null);
    });
  });
}

function postJson(endpoint, payload = {}) {
  return new Promise((resolve) => {
    const data = JSON.stringify(payload);
    const url = new URL(`${API_BASE}${endpoint}`);
    const req = http.request(
      {
        hostname: url.hostname,
        port: url.port,
        path: url.pathname,
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(data),
        },
        timeout: 2000,
      },
      (res) => {
        let body = "";
        res.on("data", (c) => (body += c));
        res.on("end", () => {
          try {
            resolve(JSON.parse(body));
          } catch {
            resolve(null);
          }
        });
      }
    );
    req.on("error", () => resolve(null));
    req.write(data);
    req.end();
  });
}

async function ensureDaemonRunning() {
  const status = await fetchJson("/api/status");
  if (status && status.daemon_running) {
    return true;
  }
  daemonProc = spawn("python3", ["-m", "daemon.main"], {
    cwd: PROJECT_ROOT,
    stdio: "pipe",
  });
  daemonProc.stdout.on("data", (d) => process.stdout.write(`[daemon] ${d}`));
  daemonProc.stderr.on("data", (d) => process.stderr.write(`[daemon] ${d}`));
  daemonProc.on("exit", (code) => {
    console.log(`[daemon] exited with code ${code}`);
    daemonProc = null;
  });

  for (let i = 0; i < 20; i++) {
    await new Promise((r) => setTimeout(r, 200));
    const s = await fetchJson("/api/status");
    if (s && s.daemon_running) return true;
  }
  return false;
}

// --- Floating Click-Through OSD HUD Window ---
function createOsdWindow() {
  const display = screen.getPrimaryDisplay();
  const { width, height } = display.workAreaSize;
  const w = 340;
  const h = 84;

  osdWindow = new BrowserWindow({
    width: w,
    height: h,
    x: Math.round((width - w) / 2),
    y: Math.round(height - h - 48),
    frame: false,
    transparent: true,
    resizable: false,
    movable: false,
    focusable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    show: false,
    hasShadow: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  osdWindow.setIgnoreMouseEvents(true);
  osdWindow.setAlwaysOnTop(true, "screen-saver");
  osdWindow.loadFile(path.join(__dirname, "renderer", "osd.html"));
}

function showOsdToast(payload) {
  if (!osdWindow || osdWindow.isDestroyed()) return;
  const display = screen.getPrimaryDisplay();
  const { x, y, width, height } = display.workArea;
  osdWindow.setPosition(Math.round(x + (width - 340) / 2), Math.round(y + height - 84 - 44));
  if (!osdWindow.isVisible()) {
    osdWindow.showInactive();
  }
  osdWindow.webContents.send("osd-show", payload);
  clearTimeout(osdHideTimeout);
  osdHideTimeout = setTimeout(() => {
    if (osdWindow && !osdWindow.isDestroyed()) {
      osdWindow.hide();
    }
  }, 1750);
}

function scheduleSseReconnect(delayMs = 2500) {
  if (isQuitting) return;
  if (sseReconnectTimer) {
    clearTimeout(sseReconnectTimer);
    sseReconnectTimer = null;
  }
  sseReconnectTimer = setTimeout(() => {
    sseReconnectTimer = null;
    connectMainSSE();
  }, delayMs);
}

function connectMainSSE() {
  if (isQuitting) return;
  if (sseReconnectTimer) {
    clearTimeout(sseReconnectTimer);
    sseReconnectTimer = null;
  }
  if (sseReq) {
    const oldReq = sseReq;
    sseReq = null;
    try {
      oldReq.removeAllListeners();
      oldReq.destroy();
    } catch {}
  }

  const req = http.get(`${API_BASE}/api/events`, (res) => {
    let buf = "";
    let scanPos = 0;

    res.on("data", (chunk) => {
      const piece = chunk.toString("utf8");
      buf += piece;

      if (buf.length > MAX_SSE_BUF_BYTES) {
        console.warn(`[LogiPulse] SSE buffer exceeded ${MAX_SSE_BUF_BYTES} bytes without delimiter; resetting connection.`);
        buf = "";
        scanPos = 0;
        req.removeAllListeners();
        res.removeAllListeners();
        try {
          req.destroy();
        } catch {}
        if (sseReq === req) sseReq = null;
        scheduleSseReconnect(2500);
        return;
      }

      let idx;
      while ((idx = buf.indexOf("\n\n", Math.max(0, scanPos - 1))) !== -1) {
        const block = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        scanPos = 0;
        for (const line of block.split("\n")) {
          if (line.startsWith("data: ")) {
            try {
              const msg = JSON.parse(line.slice(6));
              if (msg.type === "osd" && msg.data && msg.data.data) {
                showOsdToast(msg.data.data);
              } else if (
                msg.type === "profile_changed" ||
                msg.type === "device_connected" ||
                msg.type === "device_disconnected"
              ) {
                refreshTrayState();
              } else if (msg.type === "status" && msg.data) {
                latestStatus = msg.data;
                updateTrayMenu();
              }
            } catch {}
          }
        }
      }
      scanPos = buf.length;
    });

    res.on("end", () => {
      if (sseReq === req) sseReq = null;
      scheduleSseReconnect(2500);
    });
    res.on("error", () => {
      if (sseReq === req) sseReq = null;
      scheduleSseReconnect(2500);
    });
  });

  sseReq = req;
  req.on("error", () => {
    if (sseReq === req) sseReq = null;
    scheduleSseReconnect(2500);
  });
}

function updateTrayMenu() {
  if (!tray) return;
  const dev = latestStatus && latestStatus.device;
  const bat = dev ? dev.battery_percent : null;
  tray.setImage(createTrayIcon(bat, Boolean(dev)));

  const devLabel = dev
    ? `${dev.name} • ${bat ?? "?"}% (${dev.battery_status || ""}) • ${dev.current_dpi} DPI`
    : "No Logitech device connected";

  tray.setToolTip(`Logi Options+ Linux • ${devLabel}`);

  const profileItems = (latestProfiles || []).map((p) => ({
    label: p.name,
    type: "radio",
    checked: latestStatus && latestStatus.active_profile_id === p.id,
    click: async () => {
      await postJson(`/api/profiles/${p.id}/activate`);
      refreshTrayState();
      if (mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.send("refresh-ui");
      }
    },
  }));

  const dpiPresets = [800, 1200, 1600, 2400, 4000].map((d) => ({
    label: `${d} DPI`,
    type: "radio",
    checked: Boolean(dev && dev.current_dpi === d),
    enabled: Boolean(dev),
    click: async () => {
      await postJson("/api/device/dpi", { dpi: d });
      refreshTrayState();
      if (mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.send("refresh-ui");
      }
    },
  }));

  const menu = Menu.buildFromTemplate([
    { label: devLabel, enabled: false },
    { type: "separator" },
    {
      label: "Open Logi Options+",
      click: () => {
        if (mainWindow) {
          mainWindow.show();
          mainWindow.focus();
        }
      },
    },
    {
      label: "Toggle Ratchet / Free-Spin",
      enabled: Boolean(dev),
      click: async () => {
        await postJson("/api/device/toggle-smartshift");
        refreshTrayState();
      },
    },
    {
      label: "Quick DPI",
      submenu: dpiPresets,
    },
    {
      label: "Active Profile",
      submenu: profileItems.length ? profileItems : [{ label: "Default", enabled: false }],
    },
    { type: "separator" },
    {
      label: "Quit Logi Options+",
      click: () => {
        isQuitting = true;
        app.quit();
      },
    },
  ]);

  tray.setContextMenu(menu);
}

async function refreshTrayState() {
  const [status, cfg] = await Promise.all([fetchJson("/api/status"), fetchJson("/api/config")]);
  if (status) latestStatus = status;
  if (cfg && cfg.profiles) latestProfiles = cfg.profiles;
  updateTrayMenu();
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1260,
    height: 800,
    minWidth: 1040,
    minHeight: 680,
    backgroundColor: "#222325",
    title: "Logi Options+ Linux",
    frame: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.loadFile(path.join(__dirname, "renderer", "index.html"));

  mainWindow.on("close", (e) => {
    if (!isQuitting) {
      e.preventDefault();
      mainWindow.hide();
    }
  });
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (!mainWindow.isVisible()) mainWindow.show();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    await ensureDaemonRunning();
    createWindow();
    createOsdWindow();

    tray = new Tray(createTrayIcon(60, true));
    tray.on("click", () => {
      if (mainWindow) {
        if (mainWindow.isVisible()) mainWindow.hide();
        else {
          mainWindow.show();
          mainWindow.focus();
        }
      }
    });

    await refreshTrayState();
    connectMainSSE();
    setInterval(refreshTrayState, 15000);
  });

  ipcMain.handle("tray-refresh", async () => {
    await refreshTrayState();
    return true;
  });

  ipcMain.handle("win-minimize", () => {
    if (mainWindow) mainWindow.minimize();
  });

  ipcMain.handle("win-maximize", () => {
    if (!mainWindow) return;
    if (mainWindow.isMaximized()) mainWindow.unmaximize();
    else mainWindow.maximize();
  });

  ipcMain.handle("win-close", () => {
    if (mainWindow) mainWindow.close();
  });

  ipcMain.handle("save-text-file", async (_ev, { defaultName, content }) => {
    if (!mainWindow) return { saved: false };
    const res = await dialog.showSaveDialog(mainWindow, {
      defaultPath: defaultName,
    });
    if (res.canceled || !res.filePath) return { saved: false };
    fs.writeFileSync(res.filePath, content, "utf8");
    return { saved: true, filePath: res.filePath };
  });

  ipcMain.handle("open-json-file", async () => {
    if (!mainWindow) return { canceled: true };
    const res = await dialog.showOpenDialog(mainWindow, {
      properties: ["openFile"],
      filters: [{ name: "JSON Config", extensions: ["json"] }],
    });
    if (res.canceled || !res.filePaths.length) return { canceled: true };
    const raw = fs.readFileSync(res.filePaths[0], "utf8");
    return { canceled: false, data: JSON.parse(raw) };
  });

  app.on("before-quit", () => {
    isQuitting = true;
    if (sseReconnectTimer) {
      clearTimeout(sseReconnectTimer);
      sseReconnectTimer = null;
    }
    if (sseReq) {
      try {
        sseReq.removeAllListeners();
        sseReq.destroy();
      } catch {}
      sseReq = null;
    }
    if (daemonProc) {
      daemonProc.kill("SIGTERM");
    }
  });
}
