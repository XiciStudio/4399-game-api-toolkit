# 4399 Platform Toolkit

> Mavis skill + bundled Python library for working with 4399.com platform
> save data, AMF3 encoded blobs, and the 4399 private HTTP API.

This is a **Mavis skill distribution**. It contains:

- [`SKILL.md`](SKILL.md) — the skill definition (frontmatter + instructions for the Mavis AI)
- [`xici4399/`](xici4399/) — the bundled Python library (v2.1.1, 100% protocol-compatible)
- [`tests/`](tests/) — 83 unit tests, no network required
- `install.sh` / `install.bat` — one-command setup scripts

## What it does

The bundled `xici4399` library reverse-engineers and implements the 4399 platform's
private protocol:

- **AMF3 + zlib + Base64** save blob encoding (the `eNpj...` format)
- **2-layer + 3-layer MD5** signing algorithms (gamekey + verify)
- Full **HTTP client** for the 4399 platform: login, UID lookup, save read/write, rankings
- **BQTJ (爆枪突击) save XML** parser for game-specific save structures

The skill teaches the Mavis AI when to use this library, the correct function names,
and the common pitfalls (e.g., GBK title encoding, captcha preflight, salt length).

## Install

### One command (recommended)

**Linux / macOS:**

```bash
git clone https://github.com/XiciStudio/4399-game-api-toolkit.git
cd 4399-game-api-toolkit
./install.sh
```

**Windows (PowerShell):**

```powershell
git clone https://github.com/XiciStudio/4399-game-api-toolkit.git
cd 4399-game-api-toolkit
.\install.bat
```

The install script does two things:

1. `pip install -e .` — installs `xici4399` as a global Python package
2. `mavis skill install .` — installs this directory as a Mavis skill

### Manual

```bash
git clone https://github.com/XiciStudio/4399-game-api-toolkit.git
cd 4399-game-api-toolkit
pip install -e .
mavis skill install .
```

## Quick test

After install, verify everything works:

```bash
# 1. Library is importable
python -c "import xici4399; print('xici4399', xici4399.__version__)"
# → xici4399 2.1.1

# 2. All tests pass (no network required)
python -m unittest discover -s tests -v
# → Ran 83 tests in ~0.05s — OK (skipped=2)

# 3. CLI works
python -m xici4399 version
# → xici4399 2.1.1
```

## Usage in Mavis

Once installed, the skill triggers automatically when the user asks about
4399, BQTJ (爆枪突击), save data, AMF3 blobs, or the 4399 API. Example prompts:

- "Decode this 4399 save blob: eNpj48w..."
- "Edit save slot 0 of my BQTJ game to give me 99999 money"
- "Calculate the gamekey for gameid 100027788"
- "Why does my 4399 login return '请稍后再试'?"

The Mavis AI will load the skill and use `xici4399` functions directly.

## Repository structure

```
4399-game-api-toolkit/
├── SKILL.md                    # Mavis skill definition
├── README.md                   # this file
├── LICENSE                     # MIT
├── pyproject.toml              # Python package metadata
├── install.sh                  # Linux/macOS install
├── install.bat                 # Windows install
├── .gitignore
├── xici4399/                   # bundled library (v2.1.1)
│   ├── __init__.py
│   ├── __main__.py             # CLI entry: python -m xici4399
│   ├── _version.py
│   ├── bqtj.py                 # BQTJ save XML parser
│   ├── client.py               # HTTP API client
│   ├── codec.py                # AMF3 + zlib + Base64
│   ├── exceptions.py
│   ├── signing.py              # MD5 gamekey / verify
│   ├── types.py                # NewType strong types
│   ├── README.md               # library docs (PyPI long description)
│   └── DIAGNOSIS.md            # end-to-end real-API diagnosis
└── tests/                      # 83 tests, 0 network
    ├── test_bqtj.py
    ├── test_client.py
    ├── test_codec.py
    ├── test_public_api.py
    ├── test_save_integration.py   # skip by default, needs RUN_SAVE_TEST=1
    ├── test_signing.py
    └── test_types.py
```

## License

MIT — see [LICENSE](LICENSE).

## Disclaimer

This library reverse-engineers 4399.com's private protocol. **Use only for
legitimate research, personal save backup, and educational purposes.** Do not
use to bypass paid content, scrape the platform, or violate 4399's ToS.
