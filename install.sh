#!/bin/sh
# Sets up the laptop side for the current user. No sudo. Safe to run again.
set -e
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p ~/.local/bin ~/.config/systemd/user ~/.local/share/applications ~/.local/share/drift/sync
cat > ~/.local/bin/drift <<X
#!/bin/sh
export PYTHONPATH="$here/laptop"
exec /usr/bin/python3 -m drift "\$@"
X
chmod +x ~/.local/bin/drift
cat > ~/.config/systemd/user/drift.service <<X
[Unit]
Description=Drift screen time
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=%h/.local/bin/drift watch
Restart=always
RestartSec=5
Nice=10
MemoryMax=300M
NoNewPrivileges=true

[Install]
WantedBy=graphical-session.target
X
browser=$(command -v brave || command -v google-chrome-stable || echo xdg-open)
[ "$browser" = xdg-open ] && open="xdg-open http://127.0.0.1:8377" || open="$browser --app=http://127.0.0.1:8377"
cat > ~/.local/share/applications/drift.desktop <<X
[Desktop Entry]
Type=Application
Name=Drift
Comment=Screen time for laptop and phone
Exec=$open
Icon=$here/web/icon.svg
Categories=Utility;
X
systemctl --user daemon-reload
systemctl --user enable -q drift.service
systemctl --user restart drift.service
echo "Drift is running. Dashboard: http://127.0.0.1:8377"
