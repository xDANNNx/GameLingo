# Development

## Requirements

- Windows 10/11 x64 (target platform)
- Python 3.11
- Internet connection for Gemini translation
- A Gemini API key created by the user at https://aistudio.google.com/apikey

## Local setup

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

## Build

Run `BUILD_WINDOWS.bat`. The build produces a PyInstaller application directory under `dist/GameLingo`.

## Security

Never commit API keys. The desktop app stores the user's key in the operating system credential store where supported. Do not add game executables, proprietary game assets, user save files, or fan translation archives to this repository.

## Adapter policy

An engine adapter must declare supported engine versions and file formats, preserve originals, create backups before writes, and provide a reversible patch or explicit uninstall operation. Detection alone must never be presented as extraction or patch support.
