$code = @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace SimpleAutoClicker
{
    public class KeyItem
    {
        public string Name;
        public int Vk;          // virtueller Tastencode (auch fuer Maustasten)
        public bool IsMouse;
        public uint DownFlag, UpFlag, MouseData;
        public override string ToString() { return Name; }
    }

    public static class Native
    {
        [StructLayout(LayoutKind.Sequential)]
        public struct MOUSEINPUT { public int dx; public int dy; public uint mouseData; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
        [StructLayout(LayoutKind.Sequential)]
        public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
        [StructLayout(LayoutKind.Explicit)]
        public struct InputUnion { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
        [StructLayout(LayoutKind.Sequential)]
        public struct INPUT { public uint type; public InputUnion u; }

        [DllImport("user32.dll", SetLastError = true)]
        public static extern uint SendInput(uint nInputs, INPUT[] pInputs, int cbSize);
        [DllImport("user32.dll")]
        public static extern short GetAsyncKeyState(int vKey);
        [DllImport("user32.dll")]
        public static extern uint MapVirtualKey(uint uCode, uint uMapType);
        [DllImport("winmm.dll")]
        public static extern uint timeBeginPeriod(uint uPeriod);
        [DllImport("winmm.dll")]
        public static extern uint timeEndPeriod(uint uPeriod);

        const uint INPUT_MOUSE = 0, INPUT_KEYBOARD = 1;
        const uint KEYEVENTF_EXTENDEDKEY = 0x1, KEYEVENTF_KEYUP = 0x2;

        static readonly HashSet<int> Extended = new HashSet<int> {
            0x21,0x22,0x23,0x24,0x25,0x26,0x27,0x28,0x2C,0x2D,0x2E,
            0x5B,0x5C,0x5D,0x6F,0x90,0xA3,0xA5
        };

        const uint KEYEVENTF_SCANCODE = 0x8;

        static void Send(INPUT i)
        {
            SendInput(1, new INPUT[] { i }, Marshal.SizeOf(typeof(INPUT)));
        }

        static INPUT MakeInput(KeyItem k, bool up)
        {
            INPUT i = new INPUT();
            if (k.IsMouse)
            {
                i.type = INPUT_MOUSE;
                i.u.mi.dwFlags = up ? k.UpFlag : k.DownFlag;
                i.u.mi.mouseData = k.MouseData;
            }
            else
            {
                // Spiele (z. B. Unity) lesen oft den Hardware-Scancode statt des
                // virtuellen Tastencodes -> wenn moeglich als Scancode senden.
                ushort scan = (ushort)MapVirtualKey((uint)k.Vk, 0);
                uint flags = Extended.Contains(k.Vk) ? KEYEVENTF_EXTENDEDKEY : 0;
                if (up) flags |= KEYEVENTF_KEYUP;
                i.type = INPUT_KEYBOARD;
                if (scan != 0) { i.u.ki.wScan = scan; i.u.ki.dwFlags = flags | KEYEVENTF_SCANCODE; }
                else { i.u.ki.wVk = (ushort)k.Vk; i.u.ki.dwFlags = flags; }
            }
            return i;
        }

        // Taste druecken, kurz halten (damit das Spiel sie in einem Frame sieht), loslassen.
        public static void Press(KeyItem k, int holdMs)
        {
            Send(MakeInput(k, false));
            if (holdMs > 0) System.Threading.Thread.Sleep(holdMs);
            Send(MakeInput(k, true));
        }
    }

    public class MainForm : Form
    {
        ComboBox cbKey = new ComboBox();
        ComboBox cbHotkey = new ComboBox();
        NumericUpDown numInterval = new NumericUpDown();
        NumericUpDown numDuration = new NumericUpDown();
        NumericUpDown numHold = new NumericUpDown();
        const int ButtonStartDelayMs = 3000;
        volatile int startDelayMs;
        Button btnStart = new Button();
        Label lblStatus = new Label();
        System.Windows.Forms.Timer uiTimer = new System.Windows.Forms.Timer();

        CheckBox chkNatural = new CheckBox();
        NumericUpDown numJitter = new NumericUpDown();
        double runDuration;
        volatile bool stoppedByDuration;

        volatile bool running;
        Thread worker;
        bool hotkeyWasDown;
        int pressCount;
        Stopwatch runWatch = new Stopwatch();

        public MainForm()
        {
            Text = "Autoclicker";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(340, 305);
            Font = new Font("Segoe UI", 9f);
            TopMost = true;

            List<KeyItem> keys = BuildKeyList();

            AddLabel("Taste:", 15);
            cbKey.DropDownStyle = ComboBoxStyle.DropDownList;
            cbKey.SetBounds(150, 12, 175, 24);
            cbKey.MaxDropDownItems = 25;
            foreach (KeyItem k in keys) cbKey.Items.Add(k);
            cbKey.SelectedIndex = 0;
            Controls.Add(cbKey);

            AddLabel("Intervall (ms):", 50);
            numInterval.SetBounds(150, 47, 175, 24);
            numInterval.Minimum = 1; numInterval.Maximum = 3600000; numInterval.Value = 100;
            Controls.Add(numInterval);

            AddLabel("Dauer (s, 0 = endlos):", 85);
            numDuration.SetBounds(150, 82, 175, 24);
            numDuration.Minimum = 0; numDuration.Maximum = 86400; numDuration.DecimalPlaces = 1; numDuration.Value = 0;
            Controls.Add(numDuration);

            AddLabel("Haltedauer (ms):", 120);
            numHold.SetBounds(150, 117, 175, 24);
            numHold.Minimum = 0; numHold.Maximum = 10000; numHold.Value = 30;
            Controls.Add(numHold);

            AddLabel("Start/Stop-Taste:", 155);
            cbHotkey.DropDownStyle = ComboBoxStyle.DropDownList;
            cbHotkey.SetBounds(150, 152, 175, 24);
            cbHotkey.MaxDropDownItems = 25;
            foreach (KeyItem k in keys) cbHotkey.Items.Add(k);
            for (int i = 0; i < keys.Count; i++) if (keys[i].Vk == 0x75) cbHotkey.SelectedIndex = i; // F6
            Controls.Add(cbHotkey);

            chkNatural.Text = "Nat\u00fcrlich (\u00b1 ms):";
            chkNatural.SetBounds(15, 188, 135, 22);
            Controls.Add(chkNatural);
            numJitter.SetBounds(150, 187, 175, 24);
            numJitter.Minimum = 1; numJitter.Maximum = 1000; numJitter.Value = 10;
            numJitter.Enabled = false;
            Controls.Add(numJitter);
            chkNatural.CheckedChanged += delegate { numJitter.Enabled = chkNatural.Checked && chkNatural.Enabled; };

            btnStart.SetBounds(15, 227, 310, 34);
            btnStart.Text = "Start";
            btnStart.Click += delegate { Toggle(true); };
            Controls.Add(btnStart);

            lblStatus.SetBounds(15, 270, 310, 24);
            lblStatus.Text = "Gestoppt";
            Controls.Add(lblStatus);

            uiTimer.Interval = 20;
            uiTimer.Tick += OnTick;
            uiTimer.Start();

            Native.timeBeginPeriod(1);
            FormClosing += delegate { running = false; Native.timeEndPeriod(1); };
        }

        void AddLabel(string text, int y)
        {
            Label l = new Label();
            l.Text = text;
            l.SetBounds(15, y, 135, 20);
            Controls.Add(l);
        }

        static List<KeyItem> BuildKeyList()
        {
            List<KeyItem> list = new List<KeyItem>();
            list.Add(Mouse("Maus: Linksklick",   0x01, 0x0002, 0x0004, 0));
            list.Add(Mouse("Maus: Rechtsklick",  0x02, 0x0008, 0x0010, 0));
            list.Add(Mouse("Maus: Mittelklick",  0x04, 0x0020, 0x0040, 0));
            list.Add(Mouse("Maus: Seitentaste 1", 0x05, 0x0080, 0x0100, 1));
            list.Add(Mouse("Maus: Seitentaste 2", 0x06, 0x0080, 0x0100, 2));

            HashSet<int> skip = new HashSet<int> { 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0xE5, 0xE7 };
            for (int vk = 0x08; vk <= 0xFE; vk++)
            {
                if (skip.Contains(vk)) continue;
                string name = ((Keys)vk).ToString();
                int dummy;
                if (int.TryParse(name, out dummy)) continue; // undefinierter Code
                if (name.Length == 2 && name[0] == 'D' && char.IsDigit(name[1])) name = name.Substring(1);
                KeyItem k = new KeyItem();
                k.Name = "Taste: " + name;
                k.Vk = vk;
                list.Add(k);
            }
            return list;
        }

        static KeyItem Mouse(string name, int vk, uint down, uint up, uint data)
        {
            KeyItem k = new KeyItem();
            k.Name = name; k.Vk = vk; k.IsMouse = true; k.DownFlag = down; k.UpFlag = up; k.MouseData = data;
            return k;
        }

        void Toggle(bool fromButton)
        {
            if (running) StopClicking(); else StartClicking(fromButton);
        }

        void StartClicking(bool fromButton)
        {
            // Per Button gestartet: Fokus liegt auf dem Autoclicker -> 3 s Zeit,
            // um ins Spiel zu wechseln. Per Hotkey: sofort (Spiel hat den Fokus).
            startDelayMs = fromButton ? ButtonStartDelayMs : 0;
            int delay = startDelayMs;
            int hold = (int)numHold.Value;
            KeyItem key = (KeyItem)cbKey.SelectedItem;
            KeyItem hot = (KeyItem)cbHotkey.SelectedItem;
            if (key.Vk == hot.Vk)
            {
                MessageBox.Show(this, "Die Start/Stop-Taste darf nicht dieselbe Taste sein wie die geklickte Taste.", "Autoclicker");
                return;
            }
            int interval = (int)numInterval.Value;
            double duration = (double)numDuration.Value;
            int jitter = chkNatural.Checked ? (int)numJitter.Value : 0;

            pressCount = 0;
            runDuration = duration;
            stoppedByDuration = false;
            running = true;
            runWatch.Restart();
            SetInputsEnabled(false);

            worker = new Thread(delegate ()
            {
                Random rnd = new Random();
                Stopwatch wait0 = Stopwatch.StartNew();
                while (running && wait0.ElapsedMilliseconds < delay) Thread.Sleep(20);

                Stopwatch sw = Stopwatch.StartNew();
                long next = 0; // Zeitpunkt (ms) des naechsten Tastendrucks
                while (running)
                {
                    if (duration > 0 && sw.Elapsed.TotalSeconds >= duration) { stoppedByDuration = true; break; }

                    // Natuerliches Klicken: Intervall und Haltedauer bei jedem Druck
                    // zufaellig um bis zu +/- jitter ms variieren (Werte nahe 0 sind haeufiger).
                    int curInterval = Math.Max(1, interval + Vary(rnd, jitter));
                    int curHold = Math.Max(0, hold + Vary(rnd, jitter));
                    if (curHold >= curInterval) curHold = curInterval / 2; // Haltedauer muss ins Intervall passen

                    Native.Press(key, curHold);
                    Interlocked.Increment(ref pressCount);
                    next += curInterval;
                    long wait = next - sw.ElapsedMilliseconds;
                    while (running && wait > 0)
                    {
                        Thread.Sleep((int)Math.Min(wait, 50));
                        wait = next - sw.ElapsedMilliseconds;
                    }
                }
                running = false;
            });
            worker.IsBackground = true;
            worker.Start();
        }

        // Zufallswert zwischen -j und +j (Dreiecksverteilung: kleine Abweichungen haeufiger)
        static int Vary(Random rnd, int j)
        {
            if (j <= 0) return 0;
            return (rnd.Next(-j, j + 1) + rnd.Next(-j, j + 1)) / 2;
        }

        void StopClicking()
        {
            running = false;
        }

        void SetInputsEnabled(bool on)
        {
            cbKey.Enabled = on; cbHotkey.Enabled = on; numInterval.Enabled = on; numDuration.Enabled = on; numHold.Enabled = on;
            chkNatural.Enabled = on; numJitter.Enabled = on && chkNatural.Checked;
        }

        void OnTick(object sender, EventArgs e)
        {
            KeyItem hot = (KeyItem)cbHotkey.SelectedItem;
            if (hot != null)
            {
                bool down = (Native.GetAsyncKeyState(hot.Vk) & 0x8000) != 0;
                if (down && !hotkeyWasDown) Toggle(false);
                hotkeyWasDown = down;
            }

            if (running)
            {
                btnStart.Text = "Stop (" + hot + ")";
                double left = (startDelayMs - runWatch.ElapsedMilliseconds) / 1000.0;
                if (left > 0)
                    lblStatus.Text = string.Format("Start in {0:0.0} s \u2013 jetzt ins Spiel klicken!", left);
                else if (runDuration > 0)
                    lblStatus.Text = string.Format("L\u00e4uft \u2013 noch {0:0.0} s, {1} Klicks", Math.Max(0, runDuration + left), pressCount);
                else
                    lblStatus.Text = string.Format("L\u00e4uft \u2013 {0:0.0} s, {1} Klicks", -left, pressCount);
            }
            else if (!cbKey.Enabled)
            {
                SetInputsEnabled(true);
                lblStatus.Text = string.Format(stoppedByDuration
                    ? "Dauer erreicht \u2013 {0} Klicks"
                    : "Gestoppt \u2013 {0} Klicks", pressCount);
            }
            if (!running) btnStart.Text = "Start (" + hot + ")";
        }
    }

    public static class App
    {
        [STAThread]
        public static void Main()
        {
            Application.EnableVisualStyles();
            Application.Run(new MainForm());
        }
    }
}
'@

# Baut aus dem Quellcode oben die Datei "Autoclicker.exe" (ohne Konsolenfenster).
# Nur noetig, wenn du den Code oben aenderst. Danach einfach Autoclicker.exe starten.
$exe = Join-Path $PSScriptRoot 'Autoclicker.exe'
Add-Type -TypeDefinition $code -ReferencedAssemblies System.Windows.Forms, System.Drawing `
    -OutputAssembly $exe -OutputType WindowsApplication
Write-Host "Erstellt: $exe"
