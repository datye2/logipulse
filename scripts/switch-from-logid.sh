#!/usr/bin/env bash
set -euo pipefail
echo "Stopping and disabling logid so LogiPulse has exclusive HID++ 2.0 control..."
sudo systemctl disable --now logid
echo "Done! You can re-enable logid anytime with: sudo systemctl enable --now logid"
