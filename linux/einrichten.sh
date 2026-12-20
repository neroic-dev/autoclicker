#!/usr/bin/env bash
# Einmalige Einrichtung des Autoclickers.
#   bash einrichten.sh               einrichten
#   bash einrichten.sh --entfernen   Rechte wieder entfernen
set -euo pipefail

RULE=/etc/udev/rules.d/70-autoclicker.rules
MODULE=/etc/modules-load.d/autoclicker.conf

apply_rules() {
    sudo udevadm control --reload-rules
    sudo udevadm trigger --action=change --subsystem-match=input
    sudo udevadm trigger --action=change --subsystem-match=misc --sysname-match=uinput
    sudo udevadm settle
}

if [[ "${1:-}" == "--entfernen" ]]; then
    sudo rm -f "$RULE" "$MODULE"
    apply_rules
    echo "Entfernt. Nach einem Neustart sind die Rechte vollständig zurückgesetzt."
    exit 0
fi

if ! command -v python3 >/dev/null || ! python3 -c 'import tkinter' 2>/dev/null; then
    echo "Installiere Python und tkinter ..."
    if command -v apt-get >/dev/null; then
        sudo apt-get update
        sudo apt-get install -y python3 python3-tk
    elif command -v dnf >/dev/null; then
        sudo dnf install -y python3 python3-tkinter
    elif command -v pacman >/dev/null; then
        sudo pacman -S --needed python tk
    elif command -v zypper >/dev/null; then
        sudo zypper install -y python3 python3-tk
    else
        echo "Bitte python3 und tkinter über deine Paketverwaltung installieren." >&2
        exit 1
    fi
fi

# Der am PC angemeldete Benutzer darf virtuelle Tasten senden und Eingabegeräte lesen.
echo "Richte Zugriffsrechte ein ..."
sudo modprobe uinput
echo uinput | sudo tee "$MODULE" >/dev/null
sudo tee "$RULE" >/dev/null <<'EOF'
KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"
KERNEL=="event*", SUBSYSTEM=="input", TAG+="uaccess"
EOF
apply_rules

echo
cd "$(dirname "$0")"
if python3 autoclicker.py --test; then
    echo
    echo "Fertig. Starten mit: python3 autoclicker.py"
else
    echo
    echo "Der Selbsttest ist fehlgeschlagen. Bitte einmal neu anmelden oder neu starten"
    echo "und dann erneut testen: python3 autoclicker.py --test"
    exit 1
fi
