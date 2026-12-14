# chrysaki-t3

Chrysaki themes for [T3 Code](https://t3.codes), plus a stats page for the browser panel. For the Claude Code terminal and the Claude desktop app, use [chrysaki-claude](https://github.com/Kiriketsuki/chrysaki-claude).

![Chrysaki Padoru](themes/preview-padoru.png)

## Themes

| Theme | Look |
|:---|:---|
| [Chrysaki](themes/chrysaki.json) | The base Chrysaki palette for each colour role, with CSS for the header, the composer and the usage card |
| [Contour](themes/chrysaki-contour.json) | A sea chart behind the chat, with sharks, boats and a sea serpent that move |
| [Forge](themes/chrysaki-forge.json) | A smithy in colour ASCII cell art: a hearth, a smith and a molten seam |
| [Night Glass](themes/chrysaki-night-glass.json) | An observatory under an animated night sky, with an orrery sidebar and a star chart composer |
| [Padoru](art/padoru/chrysaki-padoru.template.json) | A winter night with snow and stars. Padoru sways on the composer, spins while an agent works, and the composer sings the chorus. See [Padoru](#padoru) |

All themes are dark only.

### Night Glass

![Night Glass](themes/preview-night-glass.png)

### Contour

![Contour](themes/preview-contour.png)

![Contour composer](themes/preview-contour-composer.png)

### Forge

![Forge](themes/preview-forge.png)

![Forge composer](themes/preview-forge-composer.png)

## Install a theme

Open this repo as a project in T3 Code. `t3.json` adds one project script for each theme, such as **Theme: Chrysaki Contour**. The script installs the theme and changes the app to it. **Theme: install all five** installs every theme and changes nothing.

From a terminal:

```bash
t3 theme set themes/chrysaki-contour.json
```

The app keeps installed themes in `~/.t3/userdata/themes/`.

- **Night Glass** also needs its sky, `themes/chrysaki-night-glass.webp`. `t3 theme set` copies only the JSON, so use the project script.
- **Contour** uses a handwriting font from Windows or macOS. On Linux, install [Comic Neue](https://comicneue.com) to `~/.local/share/fonts/`.

## Padoru

The repo does not ship the Padoru image or the song. The character is Nero Claudius from Fate in the Padoru meme, and the copyright belongs to its owners. Keep both files in `local-art/padoru/`. Git ignores that folder.

### Theme

1. Save the image as `local-art/padoru/padoru.webp` or `padoru.png`. To cut out a flat background, run `python3 art/padoru/render.py prepare <source image>`.
2. Run the project script **Theme: Chrysaki Padoru**, or `node scripts/install-padoru.mjs`.

The script puts the image into the installed copy of the theme and changes the app to it. If the image is missing, the script stops and names the folder. Do not publish the template in `art/padoru/` directly, because it holds no image.

While a turn works, Padoru spins and the label above the composer shows the chorus lines in time with the song. CSS cannot hear the audio, so the label also sings when no song plays. Reduced motion stops the snow, the stars and Padoru.

To change the scene or the CSS, edit `art/padoru/chrysaki-padoru.css`, then run `python3 art/padoru/render.py scene` and `python3 art/padoru/render.py theme`.

### Song

A systemd user service plays the chorus when an agent turn starts. Linux with Hyprland only. It needs `pw-play` or `paplay`.

1. Save one pass of the chorus, about 11 s, as `local-art/padoru/padoru-song.ogg`.
2. Run `scripts/padoru-song/install.sh`.

| Rule | Behaviour |
|:---|:---|
| Theme | Plays only while the desktop app shows `chrysaki-padoru` |
| Focus | Plays only for a turn in the chat on screen |
| Overlap | A turn start never restarts a song that plays |
| Cooldown | 10 s after the song ends. Set `PADORU_SONG_COOLDOWN` in the unit to change it |
| Doubt | If any check cannot decide, the service stays silent |

| Task | Command |
|:---|:---|
| Stop the song | `~/.local/share/chrysaki-t3/padoru-song/padoru-song.sh stop` |
| Switch off | Create `~/.config/chrysaki-t3/padoru-song/off`. Delete it to switch on |
| Show state | `~/.local/share/chrysaki-t3/padoru-song/padoru-song.sh status` |
| Read the log | `journalctl --user -u chrysaki-padoru-song` |
| Remove | `scripts/padoru-song/install.sh --uninstall` |

How it works:

- **Trigger.** The service watches `~/.t3/userdata/logs/server.trace.ndjson` for `ProviderTurnAnalytics.runStarted`. T3 Code writes that span for every turn, for Claude and for Codex.
- **Theme.** `app-theme.py` reads the theme that the desktop app shows from its LevelDB storage in `~/.config/t3code-v2/Local Storage/leveldb`. It reads the keys `t3code:theme` and `t3code:theme-halves:v1`, and takes the newest write. The saved theme from `t3 theme show` does not count, because it is only a default for new windows.
- **Focus.** `focus.py` finds the thread of the turn in the trace. It compares the app window title, `<project> / <thread>`, with the thread titles in `~/.t3/userdata/statev2.sqlite`. Two live threads with the same title in one project stay silent.

## Stats page

T3 Code draws nothing that a Claude Code mod sends, so the statusline of chrysaki-claude does not show there. The stats mod writes the stats of each session to a file and serves one page with all sessions.

1. Copy `mods/chrysaki-t3-stats` to a folder outside this checkout, such as `~/.local/share/claude-code-mods/chrysaki-t3-stats`.
2. Add that folder to `CLAUDE_CODE_PLUGIN_DIRS` in the `env` block of `~/.claude/settings.json`. Separate folders with `:` on Linux and `;` on Windows.
3. Start a new thread. The mod starts the page server.
4. Open `http://127.0.0.1:4517` in the T3 Code browser panel.

See the [mod README](mods/chrysaki-t3-stats/README.md) for the options.

## Notes

### What a mod can do in T3 Code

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
| Pane, band, toast, status text, look | Not drawn |

A mod in T3 Code can guard, rewrite and add tools. It cannot show anything.

### The usage card

- It shows the percent that remains. The theme adds the word `left` to each value.
- It reads the Claude login of the machine. Behind a hub, it shows the login account, not the seat that serves the session. The stats page shows the seat.

## Develop

```bash
claude plugin validate mods/chrysaki-t3-stats
claude plugin test mods/chrysaki-t3-stats
python3 -m pytest scripts/padoru-song
```

Colours come from [chrysaki-core](https://github.com/Kiriketsuki/chrysaki-core). The theme files hold copies of the token values.
