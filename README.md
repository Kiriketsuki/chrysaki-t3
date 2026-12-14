# chrysaki-t3

Chrysaki for [T3 Code](https://t3.codes). This repo is the alternative to [chrysaki-claude](https://github.com/Kiriketsuki/chrysaki-claude) for sessions that run in T3 Code. Use chrysaki-claude for the Claude Code terminal and the Claude desktop app.

T3 Code draws nothing that a Claude Code mod sends: no pane, no band, no toast and no status text. So the statusline and the panes of chrysaki-claude do not show there. This repo gives the same things by the two routes that T3 Code does have: a theme file and a page in the browser panel.

| Part | What it does |
|:---|:---|
| [`themes/chrysaki.json`](themes/chrysaki.json) | The Chrysaki look for the T3 Code app: colours for each role, plus CSS for the header, the composer and the usage card |
| [`themes/chrysaki-contour.json`](themes/chrysaki-contour.json) | A sea chart behind the chat, with sharks, boats and a sea serpent that move, and a chart that reacts to a press and to a hover |
| [`themes/chrysaki-forge.json`](themes/chrysaki-forge.json) | A smithy in colour ASCII cell art: a hearth, a smith and a molten seam |
| [`themes/chrysaki-night-glass.json`](themes/chrysaki-night-glass.json) | An observatory under an animated night sky: a galaxy, a moon and a comet in soft voxel splats, an orrery sidebar and a star chart composer. The sky is the file `chrysaki-night-glass.webp` beside the theme |
| [`chrysaki-padoru`](art/padoru/chrysaki-padoru.template.json) | A winter night in navy, Santa red, gold and snow white: a cabin, a tree, falling snow and twinkling stars. Padoru sways on the composer, and spins in place while an agent works. The label above the composer sings the chorus in time with the song. The Padoru image is not in this repo. See [Padoru](#padoru) |
| [`t3.json`](t3.json) | Project scripts that install a theme and change the app to it |
| [`mods/chrysaki-t3-stats`](mods/chrysaki-t3-stats/) | Writes the stats of each session to a file and serves one page with all sessions. The page replaces the statusline |

## What a mod can do in T3 Code

Tested on T3 Code 0.1.10 with Claude Code 2.1.327, on Windows.

| Feature | Result |
|:---|:---|
| Load from `CLAUDE_CODE_PLUGIN_DIRS` | Works |
| `tool.call` hook: deny or rewrite a tool call | Works |
| `prompt.submit` and `turn.complete` hooks | Work |
| A model tool from `$.tool.register` | Works |
| File, clock, process and environment calls | Work |
| Slash command from `$.command.register` | Does not show in the command menu |
| System prompt section from `prompt.compose` | The engine skips the hook |
| Pane, band, toast, status text, look | Not drawn. No surface attaches |

A mod in T3 Code can guard, rewrite and add tools. It cannot show anything.

## Install

### Theme

Open this repo as a project in T3 Code. Its `t3.json` adds one project script for each theme, such as **Theme: Chrysaki Contour**. A script installs the theme file from this repo and changes the app to it.

From a terminal, the same step is:

```bash
t3 theme set themes/chrysaki-contour.json
```

The app keeps installed themes in `~/.t3/userdata/themes/`. A copy of a theme file into that folder also installs it.

Night Glass also needs its sky, `themes/chrysaki-night-glass.webp`, in that folder. `t3 theme set` copies only the theme file. The project script **Theme: Chrysaki Night Glass** copies both.

### Padoru

This repo does not ship the Padoru image. The character is Nero Claudius from Fate in the Padoru meme art, and its copyright belongs to its owners. Get the image yourself and keep it local:

1. Save the image as `local-art/padoru/padoru.webp` or `local-art/padoru/padoru.png`. Git ignores `local-art/`.
2. If the image has a flat background, cut it out with `python3 art/padoru/render.py prepare <source image>`. The command writes `local-art/padoru/padoru.webp`.
3. Run the project script **Theme: Chrysaki Padoru**, or `node scripts/install-padoru.mjs` from a terminal.

The script embeds the image in the installed copy of the theme in `~/.t3/userdata/themes/`, copies the scene `themes/chrysaki-padoru.webp` beside it, and changes the app to the theme. If the image is missing, the script stops with a message that names the folder. The theme template lives at `art/padoru/chrysaki-padoru.template.json`, outside `themes/`, because it has no image and must never be published directly.

The scene is drawn in code. `python3 art/padoru/render.py scene` renders it, and `python3 art/padoru/render.py theme` builds the theme template from `art/padoru/chrysaki-padoru.css`. Reduced motion stops the snow, the twinkle and Padoru.

While a turn works, the label above the composer shows the chorus lines in time with the song: "Hashire sori yo", "Kaze no you ni", "Tsukimihara wo", "Padoru padoru". The lines run on a CSS clock that starts when the working row appears, with a 0.8 s delay for the song start. CSS cannot hear the audio, so the label also sings when no song plays, for example in the cooldown or in a chat that was already working when you opened it.

Contour sets its cards in a handwriting font of Windows or macOS. Linux has none of them, so the theme uses [Comic Neue](https://comicneue.com) there. Install it to `~/.local/share/fonts/`.

The themes are dark only. Chrysaki has no light palette.

### Stats page

1. Copy `mods/chrysaki-t3-stats` to a folder outside this checkout, such as `~/.local/share/claude-code-mods/chrysaki-t3-stats`. A branch switch in the checkout must not change what each session loads.
2. Add that folder to `CLAUDE_CODE_PLUGIN_DIRS`. Separate folders with `:` on Linux and `;` on Windows. Set it in the `env` block of `~/.claude/settings.json`, or in the managed settings file of the machine.
3. Start a new thread. The mod starts the page server on the first session.
4. Open `http://127.0.0.1:4517` in the T3 Code browser panel.

See the [mod README](mods/chrysaki-t3-stats/README.md) for the options and the file format.

### Padoru song

While the desktop app shows the `chrysaki-padoru` theme, a small service plays the Padoru chorus ("hashire sori yo, kaze no you ni") when an agent turn starts in the chat that the app shows. Linux with Hyprland only. It needs `pw-play` or `paplay`.

The trigger is the T3 Code server trace file, `~/.t3/userdata/logs/server.trace.ndjson`. The server writes one `ProviderTurnAnalytics.runStarted` span for each turn that it starts. The orchestrator writes this span, not a provider adapter, so it fires for Claude and for Codex. A Claude Code hook such as `UserPromptSubmit` would miss Codex turns.

This repo does not ship the audio. Its copyright belongs to its owners. Get the song yourself and keep it local:

1. Save one pass of the chorus, about 11 s, as `local-art/padoru/padoru-song.ogg`. Git ignores `local-art/`.
2. Run `scripts/padoru-song/install.sh`.

The script copies the watcher and the song to `~/.local/share/chrysaki-t3/padoru-song/`, then starts the systemd user service `chrysaki-padoru-song`. The service does not read this checkout, so a branch switch does not break it.

| Rule | Behaviour |
|:---|:---|
| Theme | Plays only while the desktop app shows `chrysaki-padoru`. The saved environment theme from `t3 theme show` does not count, because it is only a default for new clients. The app keeps its own theme in localStorage, in `~/.config/t3code-v2/Local Storage/leveldb`, under the key `t3code:theme` or the older `t3code:theme-halves:v1`. `app-theme.py` reads the LevelDB records of both keys and takes the newest write. A delete removes that key. If the folder is missing or the reader cannot decide, the service stays silent |
| Focus | Plays only for a turn in the chat that the desktop app shows. `focus.py` reads the thread id of the turn from the same trace, and compares the app window title, `<project> / <thread>`, with the titles in `~/.t3/userdata/statev2.sqlite`. It needs Hyprland, because it reads the window title with `hyprctl`. If the window, the title or the database is missing, the service stays silent. The title cannot tell apart two live threads with the same title in the same project, so the service stays silent for both. The screen reader window title setting changes the title format, so the service then stays silent |
| Overlap | A turn start never restarts the song. While the song plays, turn starts do nothing. After it ends, the next turn start plays it again |
| Cooldown | 10 s after the song ends. Set `PADORU_SONG_COOLDOWN` in the unit to change it |
| Stop | `~/.local/share/chrysaki-t3/padoru-song/padoru-song.sh stop` stops the song that plays now |
| Off switch | Create `~/.config/chrysaki-t3/padoru-song/off` to stop the sound at each turn start. Delete the file to start it again |
| No song file | Stays silent |

Check the state with `~/.local/share/chrysaki-t3/padoru-song/padoru-song.sh status`. Read what it did with `journalctl --user -u chrysaki-padoru-song`.

To remove it, run `scripts/padoru-song/install.sh --uninstall`. The command stops and disables the service, and deletes the unit file and `~/.local/share/chrysaki-t3/padoru-song/`.

## The usage card in T3 Code

Two facts about the card in the thread details:

- It shows the percent that remains, not the percent used. The theme adds the word `left` to each value.
- It reads the Claude login of the machine and asks Anthropic for the limits of that account. On a machine that sends model requests through a hub, the card shows the login account and not the seat that serves the session. The stats page reads the hub cache and shows the seat.

## Develop

```bash
claude plugin validate mods/chrysaki-t3-stats
claude plugin test mods/chrysaki-t3-stats
```

Colours come from [chrysaki-core](https://github.com/Kiriketsuki/chrysaki-core). The theme file holds copies of the token values.
