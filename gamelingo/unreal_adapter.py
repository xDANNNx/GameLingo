"""Optional bridge to the external UEExtractor CLI for Unreal localization.

UEExtractor is not bundled. Users obtain its MIT-licensed release separately,
then select UEExtractor.exe in GameLingo. Extraction and LOCRES generation happen
in a separate output folder; this module never edits a game's PAK/IoStore files.
"""
from pathlib import Path
import csv
import os
import subprocess

MAX_ROWS = 20000
TIMEOUT_SECONDS = 30 * 60


def validate_extractor(extractor_path):
    path = Path(extractor_path).expanduser()
    if not path.is_file() or path.name.lower() != "ueextractor.exe":
        raise ValueError("Select the UEExtractor.exe application from its official release.")
    return path.resolve()


def _read_locres_csv(csv_path, max_rows=MAX_ROWS):
    csv_path = Path(csv_path)
    records = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            return records
        columns = {name.strip().lower(): name for name in reader.fieldnames if name}
        key_col = columns.get("key")
        source_col = columns.get("source")
        if not key_col or not source_col:
            return records
        for row_index, row in enumerate(reader):
            key = (row.get(key_col) or "").strip()
            source = (row.get(source_col) or "").strip()
            if not key or not source:
                continue
            if len(records) >= max_rows:
                break
            records.append({
                "file": str(csv_path),
                "key": key,
                "text": source,
                "source_format": "unreal_locres_csv",
                "unreal_csv": str(csv_path),
                "unreal_row": row_index,
            })
    return records


def extract_unreal_localization(game_root, extractor_path, output_dir,
                                path_filter="", timeout=TIMEOUT_SECONDS):
    game_root = Path(game_root).expanduser().resolve()
    output_dir = Path(output_dir).expanduser().resolve()
    if not game_root.is_dir():
        raise ValueError("The selected Unreal game folder does not exist.")
    extractor = validate_extractor(extractor_path)
    if output_dir == game_root or game_root in output_dir.parents:
        raise ValueError("Choose an export folder outside the game installation.")
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError("Choose an empty export folder so old CSV files cannot be mixed with this game.")

    # A trailing separator tells UEExtractor to emit one CSV per localization file.
    output_arg = str(output_dir) + os.sep
    command = [str(extractor), str(game_root), output_arg, "--read-locres", "--auto-exit"]
    if path_filter and path_filter.strip():
        command.append("--path=" + path_filter.strip())

    try:
        result = subprocess.run(
            command, cwd=str(extractor.parent), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("UEExtractor timed out. Try a narrower localization --path filter.") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not start UEExtractor: {exc}") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "No diagnostic output")[-3000:]
        raise RuntimeError(f"UEExtractor failed with exit code {result.returncode}:\n{detail}")

    csv_files = sorted(p for p in output_dir.rglob("*.csv") if p.is_file())
    records = []
    for csv_file in csv_files:
        parsed = _read_locres_csv(csv_file, max_rows=MAX_ROWS - len(records))
        for record in parsed:
            record["unreal_game_root"] = str(game_root)
        records.extend(parsed)
        if len(records) >= MAX_ROWS:
            break
    if not records:
        detail = (result.stdout or result.stderr or "").strip()[-1500:]
        raise RuntimeError(
            "UEExtractor completed, but no usable key/source CSV rows were found. "
            "The game may have no readable localization data, may require an AES key "
            "or .usmap mapping, or may use an unsupported archive layout."
            + (f"\n\nTool output:\n{detail}" if detail else "")
        )
    return {
        "records": records,
        "csv_files": [str(p) for p in csv_files],
        "output_dir": str(output_dir),
        "tool_output": (result.stdout or "")[-3000:],
    }


def _translated_csv(source_csv, records, translations, output_csv):
    source_csv = Path(source_csv)
    by_row = {}
    for record_index, record in enumerate(records):
        if Path(record.get("unreal_csv", "")).resolve() != source_csv.resolve():
            continue
        translation = translations.get(record_index, "")
        if translation and translation.strip():
            by_row[int(record["unreal_row"])] = (record.get("text", ""), translation.strip())
    if not by_row:
        return False

    with source_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            return False
        fieldnames = list(reader.fieldnames)
        columns = {name.strip().lower(): name for name in fieldnames if name}
        key_col = columns.get("key")
        source_col = columns.get("source")
        if not key_col or not source_col:
            raise ValueError(f"Unrecognized UEExtractor CSV columns: {source_csv.name}")
        translation_col = columns.get("translation")
        if not translation_col:
            translation_col = "Translation"
            fieldnames.append(translation_col)
        rows = list(reader)

    changed = 0
    for row_index, row in enumerate(rows):
        pair = by_row.get(row_index)
        if not pair:
            continue
        expected_source, translated = pair
        # Revalidate the source to avoid applying a stale translation to changed CSV data.
        if (row.get(source_col) or "").strip() != expected_source:
            continue
        row[translation_col] = translated
        changed += 1
    if not changed:
        return False

    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return True


def build_unreal_locres(extractor_path, records, translations, output_dir,
                        timeout=TIMEOUT_SECONDS):
    extractor = validate_extractor(extractor_path)
    output_dir = Path(output_dir).expanduser().resolve()
    game_roots = {Path(r["unreal_game_root"]).resolve() for r in records if r.get("unreal_game_root")}
    if any(output_dir == root or root in output_dir.parents for root in game_roots):
        raise ValueError("Choose a LOCRES output folder outside the original game installation.")
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError("Choose an empty LOCRES output folder to avoid overwriting previous files.")
    csv_files = sorted({Path(r["unreal_csv"]).resolve() for r in records
                        if r.get("source_format") == "unreal_locres_csv" and r.get("unreal_csv")})
    outputs = []
    for source_csv in csv_files:
        translated_csv = output_dir / f"{source_csv.stem}_GameLingo.csv"
        if not _translated_csv(source_csv, records, translations, translated_csv):
            continue
        output_locres = output_dir / f"{source_csv.stem}_ar.locres"
        command = [str(extractor), str(translated_csv), str(output_locres)]
        try:
            result = subprocess.run(
                command, cwd=str(extractor.parent), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout, check=False,
                shell=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"LOCRES generation timed out for {source_csv.name}.") from exc
        except OSError as exc:
            raise RuntimeError(f"Could not start UEExtractor: {exc}") from exc
        if result.returncode != 0 or not output_locres.is_file():
            detail = (result.stderr or result.stdout or "Output LOCRES was not created")[-2500:]
            raise RuntimeError(f"LOCRES generation failed for {source_csv.name}:\n{detail}")
        outputs.append({
            "csv": str(translated_csv),
            "locres": str(output_locres),
            "size": output_locres.stat().st_size,
        })
    if not outputs:
        raise ValueError("No translated Unreal localization rows were available to build.")
    return outputs
