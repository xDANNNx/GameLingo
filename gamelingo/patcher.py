"""Reversible, conservative patching for supported loose JSON localization files."""
from __future__ import annotations
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path


def _get_parent(data, dotted):
    parts=[]
    for part in dotted.replace("[",".").replace("]","").split("."):
        if part:
            parts.append(int(part) if part.isdigit() else part)
    node=data
    for key in parts[:-1]:
        node=node[key]
    return node,parts[-1]


def create_json_patch(game_root, records, translations, backup_root=None):
    """Patch only JSON string values whose exact extracted key and source still match."""
    root=Path(game_root).resolve()
    backup_base=Path(backup_root).resolve() if backup_root else root/".gamelingo-backups"
    timestamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session=backup_base/timestamp
    changes=[]
    grouped={}
    for index,record in enumerate(records):
        translated=translations.get(index,"")
        if not translated or not record.get("file","").lower().endswith(".json"):
            continue
        grouped.setdefault(record["file"],[]).append((record,translated))
    for relative,items in grouped.items():
        target=(root/relative).resolve()
        if root not in target.parents or not target.is_file():
            raise ValueError(f"Unsafe or missing game file: {relative}")
        try:
            data=json.loads(target.read_text(encoding="utf-8-sig"))
        except (OSError,UnicodeError,json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot safely parse {relative}: {exc}") from exc
        applied=[]
        for record,translated in items:
            try:
                parent,key=_get_parent(data,record["key"])
                original=parent[key]
            except (KeyError,IndexError,TypeError,ValueError):
                continue
            if not isinstance(original,str) or original != record["text"]:
                continue
            parent[key]=translated
            applied.append({"key":record["key"],"original":original,"translation":translated})
        if not applied:
            continue
        session.mkdir(parents=True,exist_ok=True)
        backup=session/relative
        backup.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(target,backup)
        temp=target.with_suffix(target.suffix+".gamelingo.tmp")
        temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        temp.replace(target)
        changes.append({"file":relative,"backup":str(backup),"entries":applied})
    if not changes:
        raise ValueError("No supported JSON entries matched exactly. No game files were changed.")
    manifest={"app":"GameLingo","created_utc":datetime.now(timezone.utc).isoformat(),"game_root":str(root),"changes":changes}
    session.mkdir(parents=True,exist_ok=True)
    (session/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    manifest["manifest_path"]=str(session/"manifest.json")
    (session/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return manifest


def restore_patch(manifest_path):
    manifest_path=Path(manifest_path).resolve()
    data=json.loads(manifest_path.read_text(encoding="utf-8"))
    root=Path(data["game_root"]).resolve()
    restored=[]
    for change in data["changes"]:
        target=(root/change["file"]).resolve()
        backup=Path(change["backup"]).resolve()
        try:
            backup.relative_to(manifest_path.parent)
        except ValueError:
            raise ValueError("Backup manifest references a file outside its own backup folder.")
        if root not in target.parents or not backup.is_file():
            raise ValueError(f"Cannot safely restore {change['file']}")
        shutil.copy2(backup,target)
        restored.append(str(target))
    return restored


def _subtitle_lines(block):
    lines=block.splitlines(keepends=True)
    if not lines:
        return lines, [], ""
    text_indexes=[]
    visible=[]
    for index,line in enumerate(lines):
        value=line.strip()
        if not value:
            continue
        if re.match(r"^(\d+|[\d:,. -]+-->.*|WEBVTT|NOTE)(\s|$)",value,re.I):
            continue
        text_indexes.append(index)
        visible.append(value)
    return lines,text_indexes," ".join(visible)


def create_subtitle_patch(game_root, records, translations):
    """Reversibly patch plain-text SRT/VTT cues after exact source validation."""
    root=Path(game_root).resolve()
    if not root.is_dir():
        raise ValueError("The selected game folder does not exist.")
    grouped={}
    for index,record in enumerate(records):
        relative=str(record.get("file",""))
        if Path(relative).suffix.lower() not in {".srt",".vtt"}:
            continue
        translated=str(translations.get(index,"")).strip()
        if translated:
            match=re.fullmatch(r"subtitle:(\d+)",str(record.get("key","")))
            if match:
                grouped.setdefault(relative,[]).append((int(match.group(1)),record.get("text",""),translated))

    prepared=[]
    for relative,items in grouped.items():
        raw_path=root/relative
        target=raw_path.resolve()
        if raw_path.is_symlink() or root not in target.parents or not target.is_file():
            raise ValueError(f"Unsafe or missing subtitle file: {relative}")
        try:
            original_bytes=target.read_bytes()
            has_bom=original_bytes.startswith(b"\xef\xbb\xbf")
            original_text=original_bytes.decode("utf-8-sig")
        except (OSError,UnicodeError) as exc:
            raise ValueError(f"Cannot safely read {relative}: {exc}") from exc
        blocks=re.split(r"(\r?\n[ \t]*\r?\n)",original_text)
        applied=[]
        for cue_index,source,translated in items:
            block_position=cue_index*2
            if block_position>=len(blocks):
                continue
            lines,text_indexes,visible=_subtitle_lines(blocks[block_position])
            if not text_indexes or visible!=source:
                continue
            # Keep cue timing/identifiers. Only plain-text cues are rewritten;
            # inline HTML/ruby/speaker markup is deliberately left untouched.
            if any("<" in lines[i] or ">" in lines[i] for i in text_indexes):
                continue
            first=text_indexes[0]
            ending="\r\n" if lines[first].endswith("\r\n") else "\n" if lines[first].endswith("\n") else ""
            lines[first]=translated+ending
            for remove_index in reversed(text_indexes[1:]):
                del lines[remove_index]
            blocks[block_position]="".join(lines)
            applied.append({"cue":cue_index,"original":source,"translation":translated})
        if applied:
            updated="".join(blocks).encode("utf-8")
            if has_bom:
                updated=b"\xef\xbb\xbf"+updated
            prepared.append((relative,target,original_bytes,updated,applied))

    if not prepared:
        raise ValueError("No plain-text SRT/VTT cues matched exactly. No game files were changed.")

    session=(root/".gamelingo-backups"/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")).resolve()
    session.mkdir(parents=True,exist_ok=False)
    changes=[]
    written=[]
    try:
        for relative,target,original_bytes,updated,entries in prepared:
            backup=session/relative
            backup.parent.mkdir(parents=True,exist_ok=True)
            backup.write_bytes(original_bytes)
            temp=target.with_name(target.name+".gamelingo.tmp")
            temp.write_bytes(updated)
            shutil.copystat(target,temp)
            temp.replace(target)
            written.append((target,backup))
            changes.append({"file":relative,"backup":str(backup),"entries":entries})
        manifest={"app":"GameLingo","format":"SRT/VTT","created_utc":datetime.now(timezone.utc).isoformat(),"game_root":str(root),"changes":changes}
        manifest_path=session/"manifest.json"
        manifest["manifest_path"]=str(manifest_path)
        manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
        return manifest
    except Exception:
        for target,backup in reversed(written):
            if backup.is_file():
                shutil.copy2(backup,target)
        raise
