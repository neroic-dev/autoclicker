# Autoclicker

**Der Autoclicker, den du immer gesucht hast.** Super einfach, kostenlos und sofort mit allen Funktionen nutzbar.

**Kein Kauf. Kein Lizenzschlüssel. Kein Konto. Keine Testphase. Keine Werbung.**

Und so einfach geht's:

1. Taste auswählen
2. Intervall einstellen
3. **F6** drücken, fertig. Noch einmal **F6** stoppt.

## Warum dieser Autoclicker?

- **Super einfach:** Alle Einstellungen passen in ein kleines Fenster, ohne Menüs und ohne Einarbeitung.
- **Von Anfang an vollständig:** Es gibt keine Bezahlversion und keine gesperrten Funktionen.
- **Maus und Tastatur:** Er wiederholt nicht nur Mausklicks, sondern auch Tastaturtasten.
- **Gut für Spiele:** Die Haltedauer ist einstellbar, damit kurze Tastendrücke nicht verloren gehen.
- **Unter Windows ohne Installation:** Eine einzige kleine Datei, herunterladen und starten.
- **Offener Quellcode:** Du kannst selbst nachsehen, was das Programm macht. Es stellt keine Internetverbindung her.
- **Windows und Linux:** Dieselben Einstellungen auf beiden Systemen, die Linux-Version ist für X11 und Wayland ausgelegt (noch ungetestet).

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

**[Autoclicker.exe herunterladen](https://github.com/neroic-dev/autoclicker/releases/latest/download/Autoclicker.exe)** und starten. Eine Installation ist nicht nötig.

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

## Lizenz

[MIT](LICENSE): Du darfst den Autoclicker frei nutzen, verändern und weitergeben.
