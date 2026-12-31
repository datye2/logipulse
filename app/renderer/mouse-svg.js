/**
 * Interactive SVG diagrams for Logitech MX Master 3S (Top View & Side View).
 * Each hotspot corresponds to a real HID++ Control ID (CID).
 */

function renderMouseTopSVG(selectedCid) {
  const cls = (cid) => `hotspot ${selectedCid === cid ? "selected" : ""}`;
  return `
  <svg viewBox="0 0 460 440" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <linearGradient id="bodyGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#2b3245"/>
        <stop offset="55%" stop-color="#1c2130"/>
        <stop offset="100%" stop-color="#141824"/>
      </linearGradient>
      <linearGradient id="wheelGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#8b96ad"/>
        <stop offset="50%" stop-color="#5a6378"/>
        <stop offset="100%" stop-color="#2f3647"/>
      </linearGradient>
      <filter id="glow">
        <feGaussianBlur stdDeviation="3" result="blur"/>
        <feMerge>
          <feMergeNode in="blur"/>
          <feMergeNode in="SourceGraphic"/>
        </feMerge>
      </filter>
    </defs>

    <!-- Thumb Wing / Ergonomic Rest -->
    <path d="M126 175 C94 198, 86 268, 108 320 C122 352, 152 365, 166 368 Z"
          fill="#181c28" stroke="#364059" stroke-width="2"/>

    <!-- Main MX Master 3S Shell -->
    <path d="M168 62
             C195 36, 265 36, 294 62
             C326 92, 336 168, 330 248
             C324 330, 292 396, 232 398
             C176 400, 140 356, 134 292
             C128 228, 136 112, 168 62 Z"
          fill="url(#bodyGrad)" stroke="#3e4966" stroke-width="2.2"/>

    <!-- Left/Right Click Split -->
    <path d="M231 44 L231 182" stroke="#111520" stroke-width="2.5"/>
    <path d="M148 168 Q231 186 318 168" fill="none" stroke="#2c344a" stroke-width="1.5"/>

    <!-- MagSpeed Metal Scroll Wheel -->
    <rect x="219" y="84" width="24" height="58" rx="11" fill="url(#wheelGrad)" stroke="#111520" stroke-width="2"/>
    <line x1="224" y1="96" x2="238" y2="96" stroke="#1b2030" stroke-width="1.4"/>
    <line x1="224" y1="106" x2="238" y2="106" stroke="#1b2030" stroke-width="1.4"/>
    <line x1="224" y1="116" x2="238" y2="116" stroke="#1b2030" stroke-width="1.4"/>
    <line x1="224" y1="126" x2="238" y2="126" stroke="#1b2030" stroke-width="1.4"/>

    <!-- SmartShift Mode Shift Button -->
    <rect x="223" y="155" width="16" height="22" rx="6" fill="#2c344a" stroke="#536080" stroke-width="1.5"/>

    <!-- Side Thumb Wheel (Edge) -->
    <rect x="122" y="168" width="12" height="36" rx="4" fill="#6b768f" stroke="#141824" stroke-width="1.5"/>

    <!-- Forward & Back Side Buttons -->
    <rect x="123" y="212" width="10" height="22" rx="3" fill="#3a445e"/>
    <rect x="125" y="239" width="10" height="22" rx="3" fill="#3a445e"/>

    <!-- Subtle Logi Emblem -->
    <text x="231" y="346" text-anchor="middle" fill="#4b5673" font-size="13" font-weight="700" letter-spacing="2">logi</text>

    <!-- Callout Lines & Interactive Hotspots -->
    <!-- Middle Click (0x0052) -->
    <line x1="243" y1="113" x2="352" y2="96" stroke="#364260" stroke-dasharray="3 3"/>
    <g class="${cls("0x0052")}" data-cid="0x0052" filter="url(#glow)">
      <circle class="ring" cx="231" cy="113" r="14"/>
      <circle class="core" cx="231" cy="113" r="4.5"/>
    </g>
    <text class="hotspot-label" x="358" y="100">Middle Click</text>

    <!-- Mode Shift Button (0x00C4) -->
    <line x1="239" y1="166" x2="352" y2="166" stroke="#364260" stroke-dasharray="3 3"/>
    <g class="${cls("0x00C4")}" data-cid="0x00C4" filter="url(#glow)">
      <circle class="ring" cx="231" cy="166" r="14"/>
      <circle class="core" cx="231" cy="166" r="4.5"/>
    </g>
    <text class="hotspot-label" x="358" y="170">Mode Shift</text>

    <!-- Forward Button (0x0056) -->
    <line x1="123" y1="223" x2="62" y2="205" stroke="#364260" stroke-dasharray="3 3"/>
    <g class="${cls("0x0056")}" data-cid="0x0056" filter="url(#glow)">
      <circle class="ring" cx="128" cy="223" r="13"/>
      <circle class="core" cx="128" cy="223" r="4"/>
    </g>
    <text class="hotspot-label" x="12" y="209">Forward</text>

    <!-- Back Button (0x0053) -->
    <line x1="125" y1="252" x2="62" y2="255" stroke="#364260" stroke-dasharray="3 3"/>
    <g class="${cls("0x0053")}" data-cid="0x0053" filter="url(#glow)">
      <circle class="ring" cx="130" cy="252" r="13"/>
      <circle class="core" cx="130" cy="252" r="4"/>
    </g>
    <text class="hotspot-label" x="28" y="259">Back</text>

    <!-- Gesture Button (0x00C3) -->
    <line x1="112" y1="304" x2="62" y2="318" stroke="#364260" stroke-dasharray="3 3"/>
    <g class="${cls("0x00C3")}" data-cid="0x00C3" filter="url(#glow)">
      <circle class="ring" cx="114" cy="304" r="15"/>
      <circle class="core" cx="114" cy="304" r="5"/>
    </g>
    <text class="hotspot-label" x="12" y="322">Gesture</text>
  </svg>
  `;
}

function renderMouseSideSVG(selectedCid) {
  const cls = (cid) => `hotspot ${selectedCid === cid ? "selected" : ""}`;
  return `
  <svg viewBox="0 0 500 320" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <linearGradient id="sideGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#2c3347"/>
        <stop offset="100%" stop-color="#151925"/>
      </linearGradient>
    </defs>

    <!-- MX Master 3S Side Profile -->
    <path d="M58 232
             C74 150, 148 92, 245 88
             C338 84, 415 128, 444 198
             C452 218, 446 238, 424 242
             L76 242 C60 242, 54 240, 58 232 Z"
          fill="url(#sideGrad)" stroke="#3e4966" stroke-width="2.2"/>

    <!-- Thumb Rest Wing -->
    <path d="M132 238 C164 195, 250 188, 314 238 Z"
          fill="#1b2030" stroke="#364059" stroke-width="1.8"/>

    <!-- MagSpeed Wheel Peek -->
    <path d="M332 98 C355 86, 384 96, 392 118" fill="none" stroke="#7d88a1" stroke-width="10" stroke-linecap="round"/>

    <!-- Thumb Wheel -->
    <rect x="266" y="138" width="54" height="20" rx="8" fill="#6b768f" stroke="#151925" stroke-width="2"/>

    <!-- Forward & Back Buttons -->
    <rect x="224" y="168" width="38" height="14" rx="5" fill="#3a445e" stroke="#5a688c"/>
    <rect x="178" y="172" width="38" height="14" rx="5" fill="#3a445e" stroke="#5a688c"/>

    <!-- Hotspots -->
    <!-- Mode Shift (0x00C4) -->
    <g class="${cls("0x00C4")}" data-cid="0x00C4">
      <circle class="ring" cx="305" cy="96" r="14"/>
      <circle class="core" cx="305" cy="96" r="4.5"/>
    </g>
    <text class="hotspot-label" x="278" y="68">Mode Shift</text>

    <!-- Middle Click (0x0052) -->
    <g class="${cls("0x0052")}" data-cid="0x0052">
      <circle class="ring" cx="366" cy="100" r="14"/>
      <circle class="core" cx="366" cy="100" r="4.5"/>
    </g>
    <text class="hotspot-label" x="386" y="96">Middle Click</text>

    <!-- Forward (0x0056) -->
    <g class="${cls("0x0056")}" data-cid="0x0056">
      <circle class="ring" cx="243" cy="175" r="13"/>
      <circle class="core" cx="243" cy="175" r="4"/>
    </g>
    <text class="hotspot-label" x="245" y="130">Forward</text>

    <!-- Back (0x0053) -->
    <g class="${cls("0x0053")}" data-cid="0x0053">
      <circle class="ring" cx="197" cy="179" r="13"/>
      <circle class="core" cx="197" cy="179" r="4"/>
    </g>
    <text class="hotspot-label" x="150" y="145">Back</text>

    <!-- Gesture Button (0x00C3) -->
    <g class="${cls("0x00C3")}" data-cid="0x00C3">
      <circle class="ring" cx="220" cy="224" r="16"/>
      <circle class="core" cx="220" cy="224" r="5"/>
    </g>
    <text class="hotspot-label" x="172" y="275">Gesture Button (Thumb)</text>
  </svg>
  `;
}

window.renderMouseTopSVG = renderMouseTopSVG;
window.renderMouseSideSVG = renderMouseSideSVG;
