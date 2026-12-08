# MangaPDF

Download every image on a web page (for example a manga chapter) and merge them into a single PDF, in page order.

It has two modes:

- **TUI**: an interactive terminal app. Run `mangapdf` with no arguments.
- **CLI**: a one-line command for scripts. Run `mangapdf <url>`.

Works on **macOS**, **Windows**, and **Linux**.

```
┌ MangaPDF ─ web page images → PDF ──────────────────────────┐
│ URL        https://example.com/chapter-1                   │
│ File name  (auto from URL)                                 │
│ Save to    /Users/you/Downloads                            │
│ Min size   200          Workers  8                         │
│ [ Download ]  [ Cancel ]  [ Open folder ]                  │
│ Downloading images: 34/52                                  │
│ ━━━━━━━━━━━━━━━━━━━━━━━━━━━━╺━━━━━━━━━━━━━━━  65%          │
│ ╭ log ───────────────────────────────────────────────────╮ │
│ │ Found 52 image URLs.                                   │ │
│ │ [skip] too small (120x40): .../logo.png                │ │
│ ╰────────────────────────────────────────────────────────╯ │
└ ^q Quit  ^d Download  esc Cancel  ^o Open folder ──────────┘
```

---

## Installation

Pick **one** of the options below.

### Option 1: Download the ready-made app (no Python needed)

Go to the [**Releases page**](https://github.com/didanrama30/mangas/releases/latest) and download the file for your system:

| System | File |
| --- | --- |
| Windows (64-bit) | `mangapdf-windows-x64.exe` |
| macOS (Apple Silicon: M1/M2/M3/M4) | `mangapdf-macos-arm64` |
| Linux (64-bit) | `mangapdf-linux-x64` |

> Intel Macs: use Option 2 instead.

#### Windows

1. Download `mangapdf-windows-x64.exe`. You can rename it to `mangapdf.exe`.
2. Double-click it, or run it from a terminal:
   ```powershell
   .\mangapdf.exe
   ```
3. If Windows SmartScreen says *"Windows protected your PC"*, click **More info → Run anyway**. This happens because the app is not code-signed.

For the best look, use **Windows Terminal**. It is installed by default on Windows 11 and available from the Microsoft Store on Windows 10.

**Optional: run `mangapdf` from anywhere.** Move the file to a folder such as `C:\Tools`. Then add that folder to your `PATH`: open *Start → "Edit environment variables for your account" → Path → Edit → New*.

#### macOS

Open **Terminal** in the folder where you downloaded the file, then run:

```bash
chmod +x mangapdf-macos-arm64
xattr -d com.apple.quarantine mangapdf-macos-arm64   # allow the unsigned app to run
./mangapdf-macos-arm64
```

**Optional: run `mangapdf` from anywhere:**

```bash
sudo mv mangapdf-macos-arm64 /usr/local/bin/mangapdf
mangapdf
```

#### Linux

```bash
chmod +x mangapdf-linux-x64
./mangapdf-linux-x64
```

### Option 2: Install with Python (all systems, including Intel Macs)

You need **Python 3.10 or newer**. Check with `python3 --version`; on Windows, use `py --version`.

Install it as a command-line tool with [pipx](https://pipx.pypa.io/) or [uv](https://docs.astral.sh/uv/):

```bash
# with pipx
pipx install git+https://github.com/didanrama30/mangas.git

# or with uv
uv tool install git+https://github.com/didanrama30/mangas.git
```

Then run:

```bash
mangapdf
```

To update to the latest version:

```bash
pipx upgrade mangapdf        # or: uv tool upgrade mangapdf
```

<details>
<summary>Don't have pipx? Install it first</summary>

- **macOS**: `brew install pipx && pipx ensurepath`
- **Windows**: `py -m pip install --user pipx` then `py -m pipx ensurepath`
- Restart your terminal afterwards.

</details>

### Option 3: Run from source (for development)

```bash
git clone https://github.com/didanrama30/mangas.git
cd mangas
python3 -m venv .venv
```

Activate the virtual environment:

```bash
source .venv/bin/activate          # macOS / Linux
.venv\Scripts\activate             # Windows (PowerShell or cmd)
```

Then install and run:

```bash
pip install -e .
mangapdf                           # or: python -m mangapdf
```

---

## Usage

### Interactive mode (TUI)

```bash
mangapdf
```

1. Paste the page URL into **URL**.
2. Optional: set a **File name**. By default the name is built from the URL. You can also change the **Save to** folder, which defaults to your `Downloads` folder.
3. Press **Enter** or click **Download**.
4. When it finishes, press **Ctrl+O** to show the PDF in Finder or Explorer.

| Key | Action |
| --- | --- |
| `Enter` / `Ctrl+D` | Start download |
| `Esc` | Cancel the current download |
| `Ctrl+O` | Open the output folder |
| `Ctrl+L` | Clear the log |
| `Tab` / `Shift+Tab` | Move between fields |
| `Ctrl+Q` | Quit |

You can also click with the mouse.

### Command-line mode (CLI)

```bash
mangapdf https://example.com/chapter-1
mangapdf https://example.com/chapter-1 -o chapter1.pdf -d ~/Manga
mangapdf example.com/chapter-1 --min-size 300 -w 16
```

| Option | Description | Default |
| --- | --- | --- |
| `url` | Web page URL. Leave it out to open the TUI. `https://` is added if missing. | none |
| `-o`, `--output` | Output PDF file name | built from the URL |
| `-d`, `--dir` | Folder to save the PDF in | current folder (CLI), `Downloads` (TUI) |
| `--min-size` | Skip images smaller than this many pixels in width or height. This drops icons, logos and ads. | `200` |
| `-w`, `--workers` | Number of parallel downloads | `8` |
| `--no-tui` | Ask for the URL on the command line instead of opening the TUI | off |
| `-V`, `--version` | Show the version | none |

---

## How it works

1. It fetches the page HTML.
2. It collects image URLs from `<img>` and `<source>` tags. It understands common lazy-loading attributes (`data-src`, `data-lazy-src`, `data-original`, `data-url`, `srcset`, and others), plus `<a href>` links that point straight at an image file.
3. It downloads the images in parallel and keeps them in the original page order.
4. It skips images that fail to download or are smaller than `--min-size`.
5. It converts everything to RGB, flattening transparency onto white, and saves one PDF with one image per page.

### Limitations

- **JavaScript-loaded images are not supported.** Some sites only insert images after JavaScript runs. In that case the tool reports *"No images found"*.
- Some sites block automated downloads or need you to be logged in.
- Only download content you have the right to access, and respect each site's terms of use.

---

## Building the executables yourself

PyInstaller cannot cross-compile, so you have to build each executable **on that operating system**.

```bash
pip install . pyinstaller
cd packaging
pyinstaller --noconfirm --clean mangapdf.spec
# result: packaging/dist/mangapdf   (or mangapdf.exe on Windows)
```

### Automatic builds with GitHub Actions

`.github/workflows/build.yml` builds the macOS, Windows and Linux executables on every push and pull request. The files show up under the run's **Artifacts**.

To publish a release with the executables attached, update `__version__` in `src/mangapdf/__init__.py`, then push a version tag:

```bash
git tag v1.0.0
git push origin v1.0.0
```

The workflow creates a GitHub Release and uploads all three files to it.

## Project layout

```
src/mangapdf/
  core.py      # scraping, downloading, PDF writing (no UI code)
  cli.py       # command-line entry point; opens the TUI when no URL is given
  tui.py       # Textual terminal UI
packaging/
  mangapdf.spec  # PyInstaller build config
  entry.py
.github/workflows/build.yml  # cross-platform builds and releases
```
