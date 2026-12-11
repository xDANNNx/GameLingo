"""Reversible, conservative patching for supported loose JSON localization files."""
from __future__ import annotations
import json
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
        try:
            backup.relative_to(manifest_path.parent)
        except ValueError:
            raise ValueError("Backup manifest references a file outside its own backup folder.")
        if root not in target.parents or not backup.is_file():
            raise ValueError(f"Cannot safely restore {change['file']}")
        shutil.copy2(backup,target)
        restored.append(str(target))
    return restored
