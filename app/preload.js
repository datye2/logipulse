const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("logiBridge", {
  apiBase: "http://127.0.0.1:47621",
  refreshTray: () => ipcRenderer.invoke("tray-refresh"),
  onRefreshUi: (cb) => ipcRenderer.on("refresh-ui", () => cb()),
  minimize: () => ipcRenderer.invoke("win-minimize"),
  maximize: () => ipcRenderer.invoke("win-maximize"),
  close: () => ipcRenderer.invoke("win-close"),
  saveTextFile: (defaultName, content) =>
    ipcRenderer.invoke("save-text-file", { defaultName, content }),
  openJsonFile: () => ipcRenderer.invoke("open-json-file"),
});

contextBridge.exposeInMainWorld("osdBridge", {
  onShow: (cb) => ipcRenderer.on("osd-show", (_ev, data) => cb(data)),
});
