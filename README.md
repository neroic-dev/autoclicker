# Autoclicker

Ein einfacher Autoclicker für Windows und Linux. Er wiederholt eine beliebige Maus- oder Tastaturtaste in einem festen Intervall.

| Bereit | Countdown nach Klick auf „Start“ | Läuft |
|---|---|---|
| ![Autoclicker bereit zum Start](screenshots/windows-start.png) | ![Countdown vor dem Start](screenshots/windows-countdown.png) | ![Autoclicker läuft](screenshots/windows-laeuft.png) |

*Screenshots der Windows-Version. Die Linux-Version hat dieselben Einstellungen.*

## Einstellungen

| Feld | Bedeutung |
|---|---|
| **Taste** | Maustaste (links, rechts, Mitte, Seitentasten) oder Tastaturtaste, die wiederholt wird |
| **Intervall (ms)** | Abstand zwischen zwei Tastendrücken |
| **Dauer (s)** | Automatischer Stopp nach dieser Zeit, 0 = endlos |
| **Haltedauer (ms)** | Wie lange die Taste jeweils gedrückt bleibt. Höhere Werte helfen, wenn ein Spiel Tastendrücke verpasst |
| **Start/Stop-Taste** | Startet und stoppt auch, wenn ein anderes Fenster aktiv ist (Standard: F6) |
| **Natürlich (± ms)** | Variiert Intervall und Haltedauer bei jedem Tastendruck zufällig |

Mit der Start/Stop-Taste geht es sofort los. Nach einem Klick auf den Start-Button bleiben 3 Sekunden, um in das gewünschte Fenster zu wechseln.

## Windows

[`Autoclicker.exe`](Autoclicker.exe) herunterladen und starten. Eine Installation ist nicht nötig.

Die Datei ist nicht signiert, deshalb kann Windows beim ersten Start warnen. Du kannst sie auch selbst aus dem Quellcode in [`Autoclicker.ps1`](Autoclicker.ps1) bauen:

```powershell
powershell -ExecutionPolicy Bypass -File .\Autoclicker.ps1
```

Läuft das Zielprogramm als Administrator, muss auch der Autoclicker als Administrator gestartet werden.

## Linux

> **Hinweis:** Die Linux-Version wurde noch nicht auf einem echten System getestet. Rückmeldungen sind willkommen.

Sie ist für X11 und Wayland ausgelegt und benötigt Python 3 mit tkinter sowie systemd. Im Ordner [`linux`](linux) einmalig einrichten:

```bash
bash einrichten.sh
```

Das Skript installiert fehlende Pakete (apt, dnf, pacman oder zypper), richtet die Zugriffsrechte ein und führt einen Selbsttest aus. Danach ohne sudo starten:

```bash
python3 autoclicker.py
```

**Sicherheit:** Die Einrichtung erlaubt dem angemeldeten Benutzer, Eingabegeräte direkt zu lesen und virtuelle Eingaben zu senden. Das gilt für alle Programme dieses Benutzers, sie könnten also auch Tastatureingaben mitlesen. Der Autoclicker wertet nur die gewählte Start/Stop-Taste aus und speichert nichts.

Rechte wieder entfernen (danach neu starten):

```bash
bash einrichten.sh --entfernen
```

## Hinweis zu Online-Spielen

Manche Spiele verbieten Autoclicker. Prüfe vorher die Regeln des jeweiligen Spiels.
