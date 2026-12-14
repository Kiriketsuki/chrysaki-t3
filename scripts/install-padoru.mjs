#!/usr/bin/env node
// Installs the Chrysaki Padoru theme with the Padoru image from local-art/padoru/.
//
// The repo ships no Padoru art. This script reads the image that the user keeps in
// the ignored folder local-art/padoru/, embeds it as a data URL in the installed copy
// of the theme, and copies the scene image beside it. The theme file in the repo
// keeps a marker in place of the image.
//
// Usage: node scripts/install-padoru.mjs [--no-switch] [--optional]
//   --no-switch  Install only. Do not change the active theme.
//   --optional   If the image is missing, warn and exit 0 instead of failing.

import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const THEME_ID = "chrysaki-padoru";
const SOURCE_JSON = path.join(ROOT, "art", "padoru", `${THEME_ID}.template.json`);
const SCENE = path.join(ROOT, "themes", `${THEME_ID}.webp`);
const LOCAL_DIR = path.join(ROOT, "local-art", "padoru");
const CANDIDATES = [
  ["padoru.webp", "image/webp"],
  ["padoru.png", "image/png"],
];
const MARKER = "/* @@PADORU@@ */";
// T3 Code rejects a theme whose CSS holds more than 100,000 characters.
const CSS_CAP = 100_000;

const args = new Set(process.argv.slice(2));
const noSwitch = args.has("--no-switch");
const optional = args.has("--optional");

function fail(message) {
  console.error(`install-padoru: ${message}`);
  process.exit(1);
}

function findImage() {
  for (const [name, mime] of CANDIDATES) {
    const file = path.join(LOCAL_DIR, name);
    if (fs.existsSync(file)) return { file, mime };
  }
  return null;
}

const image = findImage();
if (!image) {
  const message = [
    "The Padoru image is missing. This repo does not ship it.",
    `Save the image as ${path.join("local-art", "padoru", "padoru.webp")} or padoru.png.`,
    "To cut a flat background out of a source image, run:",
    "  python3 art/padoru/render.py prepare <source image>",
  ].join("\n");
  if (optional) {
    console.warn(`install-padoru: skipped. ${message}`);
    process.exit(0);
  }
  fail(message);
}

const theme = JSON.parse(fs.readFileSync(SOURCE_JSON, "utf8"));
if (typeof theme.css !== "string" || theme.css.split(MARKER).length !== 2) {
  fail(`${path.relative(ROOT, SOURCE_JSON)} must hold the marker ${MARKER} exactly once. Run python3 art/padoru/render.py theme.`);
}
const encoded = fs.readFileSync(image.file).toString("base64");
// --cp-has-padoru tells the theme CSS that the image is present, so it makes room for her.
const declaration = `:root { --cp-padoru: url("data:${image.mime};base64,${encoded}"); --cp-has-padoru: 1; }`;
const css = theme.css.replace(MARKER, declaration);
if (css.length > CSS_CAP) {
  fail(`The theme CSS with the image is ${css.length} characters. The cap is ${CSS_CAP}. Use a smaller image, for example 200 px high.`);
}

const base = process.env.T3CODE_HOME || path.join(os.homedir(), ".t3");
const themesDir = path.join(base, "userdata", "themes");
fs.mkdirSync(themesDir, { recursive: true });
fs.writeFileSync(path.join(themesDir, `${THEME_ID}.json`), `${JSON.stringify({ ...theme, css }, null, 2)}\n`);
fs.copyFileSync(SCENE, path.join(themesDir, `${THEME_ID}.webp`));
console.log(`installed ${THEME_ID}.json with ${path.relative(ROOT, image.file)} (css ${css.length} characters)`);
console.log(`installed ${THEME_ID}.webp`);

if (!noSwitch) {
  const result = spawnSync("t3", ["theme", "set", THEME_ID], { stdio: "inherit", shell: process.platform === "win32" });
  if (result.error) fail(`could not run t3: ${result.error.message}`);
  if (result.status !== 0) process.exit(result.status ?? 1);
}
