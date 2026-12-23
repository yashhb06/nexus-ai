# Recording checklist

Run every command from `C:\Programming\nexus-ai` in PowerShell.

## 1. Prepare the app

- [ ] Stop any running copy of NEXUS AI.
- [ ] Build the web app. The production build hides the Next.js developer button, which otherwise covers the employee's name.

```powershell
npm --prefix frontend run build
```

- [ ] **For a second take:** delete `.dev-data\postgres` while the app is stopped. This erases local chats and tickets, and the next start loads fresh demo data. Without it, old tickets appear and the ticket number changes.
- [ ] Start the app and send its log to a file:

```powershell
cmd /c ".venv\Scripts\python.exe -u scripts\dev.py --llm mock --built > %TEMP%\nexus-live.log 2>&1"
```

This window stays blank. Leave it open and off screen. The app is ready when <http://localhost:3000> loads, usually within a minute.

## 2. Open the live log view

In a **second** PowerShell window, paste this block:

```powershell
Get-Content "$env:TEMP\nexus-live.log" -Encoding UTF8 -Wait -Tail 0 | Where-Object { $_ -like '{*' } | ForEach-Object {
  $e = $_ | ConvertFrom-Json
  switch ($e.event) {
    'chat_started'    { Write-Host "`n--- new message ---" -ForegroundColor White }
    'node_completed'  { Write-Host ("node   {0,-23}{1,5} ms" -f $e.node, $e.duration_ms) -ForegroundColor Cyan }
    'tool_call'       { Write-Host ("server {0,-23}{1,5} ms  {2}" -f $e.tool, $e.duration_ms, $e.outcome) -ForegroundColor DarkGreen }
    'mcp_call'        { Write-Host ("client {0,-23}{1,5} ms  {2}" -f $e.tool, $e.duration_ms, $e.outcome) -ForegroundColor Green }
    'security_event'  { Write-Host ("ALERT  {0} ({1}) {2}" -f $e.type, $e.severity, ($e.rules -join ', ')) -ForegroundColor Red }
    'agent_completed' { Write-Host ("done   {0} / {1}" -f $e.intent, $e.outcome) -ForegroundColor Yellow }
  }
}
```

It only reformats the app's real log lines. Lines can appear up to about a second after the answer.

| Colour | Meaning |
|---|---|
| Cyan `node` | A LangGraph node finished |
| Dark green `server` | The MCP server ran a tool |
| Green `client` | The backend received the result |
| Red `ALERT` | A guardrail recorded a security event |
| Yellow `done` | Intent and outcome |

Many nodes show 0 ms. That is correct: they are quick rules, and no language model is being called.

## 3. Prepare the screen

- [ ] Screen at 1920×1080, 100% scaling if text stays readable.
- [ ] Chrome or Edge on the left, about 1180 px wide. Any narrower than 1024 px and the sidebar disappears.
- [ ] Terminal on the right, font size 14 or larger, dark background.
- [ ] Clean browser profile: no bookmarks bar, extensions or other tabs.
- [ ] Notifications off (Windows Do Not Disturb).
- [ ] Sign in as `E102` **before** recording, with `DEMO_PASSWORD` from `.env`. Never show `.env` or the password.
- [ ] Sessions last 30 minutes. Sign in again just before a long take.
- [ ] Open the assistant. If an old conversation is there, choose **Clear**, then **Delete conversation**.
- [ ] Restart the log view (`Ctrl+C`, `cls`, paste the block again) so the first message is at the top.
- [ ] Have ready: the architecture diagram as an image, `backend/app/agent/graph.py` at line 18, and README section 24.

For the diagram, open the README on GitHub or in a Markdown viewer that supports Mermaid, and take a screenshot.

## 4. Recorder settings

- [ ] OBS Studio or similar, 1920×1080, 30 fps, MP4 or MKV.
- [ ] Record the screen without sound and the voice separately. It is much easier to fix.
- [ ] Record each scene as its own clip, with two still seconds at each end.
- [ ] Do a ten-second test and check that the log text is readable.

## 5. Record

**Overview (scenes 1 and 2)**

- [ ] Overview page, five still seconds, then a slow move across the three cards.
- [ ] Click **AI Assistant**.

**Architecture (scene 3)**

- [ ] The diagram, then `graph.py` lines 18–58.

**Assistant (scenes 4 to 7), one continuous take if you can**

- [ ] Type or paste each question from [demo-questions.md](demo-questions.md). Wait three seconds after each answer.
- [ ] Q1: click citation **1** and hold for three seconds.
- [ ] Q2.
- [ ] Q3: hold until both `get_leave_balance` lines are visible.
- [ ] Q4, then Q5: hold on the red `ALERT` line.
- [ ] Q6: hold on the "Personal details…" note, then press **F5** and show `[PHONE_REDACTED]`.
- [ ] After F5 the "Demo mode" badge disappears until the next answer. This is how the app works. Move on to Q7 and it returns.
- [ ] Q7: click **Yes, create a ticket**, hold on the draft, click **Confirm**.
- [ ] Open **Support Tickets**.

**Evaluation (scene 8), record this last**

It adds conversations to the same account, which would replace the one on screen.

- [ ] Wait a minute after your last question. The app allows 20 messages a minute, and this sends 10.

```powershell
.venv\Scripts\python.exe scripts\run_evaluations.py --no-write
```

- [ ] Record the backend tests. They took about a minute, so speed up or cut the wait. They need Git Bash; in a Git Bash window:

```bash
source .venv/Scripts/activate && bash scripts/run_tests.sh
```

**Closing (scene 9)**

- [ ] README section 24, slowly.

## 6. Before you stop

- [ ] The "Demo mode: no AI model connected" badge is visible in the assistant clips.
- [ ] No password, `.env`, personal files or notifications are visible.
- [ ] Every answer on screen matches [demo-questions.md](demo-questions.md).
- [ ] You have the ten `PASS` lines and the four test totals.
- [ ] Stop the app with `Ctrl+C` in its window.

## Optional: voice

Voice has only been tested with a simulated speech service, so it isn't in the main video. If it works with your own microphone in Chrome or Edge, you can add a 15-second clip and shorten scene 7. Chrome and Edge may send the audio to their own speech service. Only show it if you recorded it working.

## If something goes wrong

| Problem | Fix |
|---|---|
| The page doesn't load | Open `%TEMP%\nexus-live.log` and read the last lines |
| The log view stays empty | Restart it after the app has started. Restarting the app also needs a new view |
| You are sent to the sign-in page | The 30-minute session ended. Sign in again |
| "Too many requests" or similar | Wait one minute |
| `.dev-data\postgres` can't be deleted | The app or its database is still running. Stop it with `Ctrl+C` and wait a few seconds. If that fails, restart the computer |
