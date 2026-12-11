"""Optional read-only Godot PCK extraction through Godot RE Tools (GDRE)."""
from pathlib import Path
import subprocess
from gamelingo.extractors import extract_folder

TIMEOUT_SECONDS = 30 * 60


def validate_gdre_tool(tool_path):
    path = Path(tool_path).expanduser()
    if not path.is_file() or path.suffix.lower() != ".exe" or "gdre" not in path.stem.lower():
        raise ValueError("Select the GDRE_Tools.exe application from the official Godot RE Tools release.")
    return path.resolve()


def extract_godot_pck(game_root, pck_path, tool_path, output_dir,
                      timeout=TIMEOUT_SECONDS):
    game_root = Path(game_root).expanduser().resolve()
    pck_path = Path(pck_path).expanduser().resolve()
    output_dir = Path(output_dir).expanduser().resolve()
    if not game_root.is_dir():
        raise ValueError("The selected Godot game folder does not exist.")
    if not pck_path.is_file() or pck_path.suffix.lower() != ".pck":
        raise ValueError("Select a Godot .pck archive. Embedded executable extraction is not enabled yet.")
    try:
        pck_path.relative_to(game_root)
    except ValueError as exc:
        raise ValueError("Choose a PCK file located inside the selected game folder.") from exc
    tool = validate_gdre_tool(tool_path)
    if output_dir == game_root or game_root in output_dir.parents:
        raise ValueError("Choose an extraction folder outside the game installation.")
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError("Choose an empty extraction folder so old files cannot be mixed with this game.")

    command = [
        str(tool), "--headless", f"--extract={pck_path}",
        f"--output={output_dir}",
    ]
    try:
        result = subprocess.run(
            command, cwd=str(tool.parent), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Godot PCK extraction timed out.") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not start Godot RE Tools: {exc}") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "No diagnostic output")[-3000:]
        raise RuntimeError(f"Godot RE Tools failed with exit code {result.returncode}:\n{detail}")

    records = extract_folder(output_dir)
    for record in records:
        relative = Path(record["file"])
        record["source_format"] = "godot_pck_extracted"
        record["godot_pck"] = str(pck_path)
        record["godot_extraction_root"] = str(output_dir)
        record["godot_internal_path"] = "res://" + relative.as_posix()
    if not records:
        detail = (result.stdout or result.stderr or "").strip()[-1500:]
        raise RuntimeError(
            "Godot RE Tools extracted the PCK, but GameLingo found no supported readable text files. "
            "The game may use compiled scripts, binary resources, encryption, or unsupported formats."
            + (f"\n\nTool output:\n{detail}" if detail else "")
        )
    return {
        "records": records,
        "pck_path": str(pck_path),
        "output_dir": str(output_dir),
        "tool_output": (result.stdout or "")[-3000:],
    }
