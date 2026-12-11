"""Safe, bounded extraction of common text-based localization formats."""
from pathlib import Path
import ast
import csv
import json
import re
import tomllib
import xml.etree.ElementTree as ET

EXTS={".txt",".srt",".vtt",".ass",".ssa",".csv",".tsv",".json",".xml",".ini",".po",".yaml",".yml",".loc",".strings",".properties",".toml",".rpy",".gd",".tres",".tscn"}
MAX_FILE_SIZE=4_000_000
MAX_ROWS=20_000
SKIP_DIRS={".git","__pycache__","node_modules","binaries","crashreports","logs","shadercache",".gamelingo-backups"}


def add(rows,file,key,text):
    text=str(text).strip()
    if 2<=len(text)<=5000 and re.search(r"[^\\W\\d_]",text,re.UNICODE) and len(rows)<MAX_ROWS:
        rows.append({"file":file,"key":str(key),"text":text})


def walk_json(obj,prefix=""):
    out=[]
    if isinstance(obj,dict):
        for k,v in obj.items():
            out.extend(walk_json(v,f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj,list):
        for i,v in enumerate(obj):
            out.extend(walk_json(v,f"{prefix}[{i}]"))
    elif isinstance(obj,str):
        out.append((prefix,obj))
    return out


def _po_string(value):
    try:
        return ast.literal_eval(value.strip())
    except (SyntaxError,ValueError):
        return ""


def _extract_po(raw,relative,rows):
    context=""
    msgid=None
    active=None
    for line in raw.splitlines()+[""]:
        stripped=line.strip()
        if stripped.startswith("msgctxt "):
            context=_po_string(stripped[8:])
            active="msgctxt"
        elif stripped.startswith("msgid_plural "):
            active="msgid_plural"
        elif stripped.startswith("msgid "):
            msgid=_po_string(stripped[6:])
            active="msgid"
        elif stripped.startswith(("msgstr ","msgstr[")):
            active="msgstr"
        elif stripped.startswith('"'):
            continuation=_po_string(stripped)
            if active=="msgid" and msgid is not None:
                msgid += continuation
        elif not stripped:
            if msgid:
                add(rows,relative,context or f"msgid:{msgid[:80]}",msgid)
            context=""
            msgid=None
            active=None


def _extract_csv(raw,relative,rows,delimiter):
    reader=csv.DictReader(raw.splitlines(),delimiter=delimiter)
    if not reader.fieldnames:
        return
    normalized={name.strip().lower():name for name in reader.fieldnames if name}
    text_columns=[normalized[k] for k in ("text","source","dialogue","subtitle","value","english","en") if k in normalized]
    key_column=next((normalized[k] for k in ("key","id","name","string_id") if k in normalized),None)
    if text_columns:
        for i,row in enumerate(reader):
            key=row.get(key_column,"") if key_column else i
            for column in text_columns:
                add(rows,relative,key,row.get(column,""))
    else:
        for i,row in enumerate(reader):
            for column,value in row.items():
                if column:
                    add(rows,relative,f"row:{i+2}.{column}",value or "")


def _extract_strings(raw,relative,rows):
    # Apple .strings text format: "key" = "value";
    pattern=re.compile(r'"((?:\\.|[^"\\])*)"\s*=\s*"((?:\\.|[^"\\])*)"\s*;',re.S)
    for key,value in pattern.findall(raw):
        try:
            key=ast.literal_eval('"'+key+'"')
            value=ast.literal_eval('"'+value+'"')
        except (SyntaxError,ValueError):
            continue
        add(rows,relative,key,value)



def _extract_godot_source(raw,relative,rows,ext):
    """Extract only explicit Godot translation calls and common UI text properties."""
    if ext == ".gd":
        pattern=re.compile(r'\btr(?:_n)?\s*\(\s*("(?:\\.|[^"\\])*")',re.M)
    else:
        pattern=re.compile(
            r'^\s*(text|dialog_text|title|description|placeholder_text|tooltip_text|bbcode_text|hint_tooltip)\s*=\s*("(?:\\.|[^"\\])*")',
            re.M|re.I,
        )
    for index,match in enumerate(pattern.finditer(raw)):
        try:
            value=ast.literal_eval(match.group(1) if ext==".gd" else match.group(2))
        except (SyntaxError,ValueError):
            continue
        line=raw.count("\n",0,match.start())+1
        add(rows,relative,f"godot:{line}:{index}",value)


def extract_file(path:Path,relative:str):
    path=Path(path)
    if path.stat().st_size>MAX_FILE_SIZE:
        return []
    raw=path.read_text(encoding="utf-8-sig",errors="replace")
    ext=path.suffix.lower()
    rows=[]
    if ext==".json":
        try:
            for k,v in walk_json(json.loads(raw)):
                add(rows,relative,k,v)
        except (json.JSONDecodeError,TypeError):
            pass
    elif ext==".xml":
        try:
            for i,node in enumerate(ET.fromstring(raw).iter()):
                if node.text:
                    add(rows,relative,node.attrib.get("id",i),node.text)
        except ET.ParseError:
            pass
    elif ext in {".csv",".tsv"}:
        try:
            _extract_csv(raw,relative,rows,"\t" if ext==".tsv" else ",")
        except csv.Error:
            pass
    elif ext in {".srt",".vtt"}:
        for i,block in enumerate(re.split(r"\n\s*\n",raw)):
            lines=[x.strip() for x in block.splitlines()]
            timestamp=next((j for j,line in enumerate(lines) if "-->" in line),None)
            if timestamp is not None:
                lines=[line for line in lines[timestamp+1:] if line]
            else:
                lines=[line for line in lines if line and not re.match(r"^(WEBVTT|NOTE)(\s|$)",line,re.I)]
            add(rows,relative,f"subtitle:{i}"," ".join(lines))
    elif ext in {".ass",".ssa"}:
        for i,line in enumerate(raw.splitlines()):
            if line.lower().startswith("dialogue:"):
                parts=line.split(",",9)
                if len(parts)==10:
                    text=re.sub(r"\{[^}]*\}","",parts[9]).replace(r"\N"," ")
                    add(rows,relative,f"dialogue:{i}",text)
    elif ext==".po":
        _extract_po(raw,relative,rows)
    elif ext==".strings":
        _extract_strings(raw,relative,rows)
    elif ext==".toml":
        try:
            for k,v in walk_json(tomllib.loads(raw)):
                add(rows,relative,k,v)
        except (tomllib.TOMLDecodeError,TypeError):
            pass
    elif ext in {".gd",".tres",".tscn"}:
        _extract_godot_source(raw,relative,rows,ext)
    elif ext==".rpy":
        ignored=("define ","default ","image ","play ","stop ","label ","python:","if ","elif ","else:","jump ","call ","return","scene ","show ","hide ","window ","screen ","style ")
        for i,line in enumerate(raw.splitlines()):
            s=line.strip()
            if not s or s.startswith("#") or s.startswith(ignored):
                continue
            match=re.match(r'^(?:[A-Za-z_][\w]*\s+)?(["\'])(.*)\1\s*$',s)
            if match:
                value=match.group(2)
                try:
                    value=ast.literal_eval(match.group(1)+value+match.group(1))
                except (SyntaxError,ValueError):
                    pass
                add(rows,relative,f"line:{i+1}",value)
    else:
        for i,line in enumerate(raw.splitlines()):
            s=line.strip()
            if not s or s.startswith(("#",";","//","[")):
                continue
            if "=" in s and ext in {".ini",".properties"}:
                k,v=s.split("=",1)
                add(rows,relative,k.strip(),v.strip().strip('"').strip("'"))
            else:
                add(rows,relative,f"line:{i+1}",s)
    return rows


def extract_folder(root:Path):
    import os
    root=Path(root)
    if not root.is_dir():
        raise ValueError("The selected game path is not a folder.")
    rows=[]
    for current,directories,files in os.walk(root,followlinks=False):
        directories[:]=[d for d in directories if d.lower() not in SKIP_DIRS and not (Path(current)/d).is_symlink()]
        for filename in files:
            p=Path(current)/filename
            if p.suffix.lower() not in EXTS or p.is_symlink():
                continue
            try:
                rows.extend(extract_file(p,str(p.relative_to(root))))
            except (OSError,ValueError):
                continue
            if len(rows)>=MAX_ROWS:
                return rows[:MAX_ROWS]
    unique=[]
    seen=set()
    for row in rows:
        key=(row["file"],row["key"],row["text"])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique[:MAX_ROWS]
