from pathlib import Path
import ast
import csv
import json
import re
import xml.etree.ElementTree as ET

EXTS={".txt",".srt",".vtt",".ass",".ssa",".csv",".tsv",".json",".xml",".ini",".po",".yaml",".yml",".loc",".strings",".properties",".toml",".rpy"}
MAX_FILE_SIZE=4_000_000


def add(rows,file,key,text):
    text=str(text).strip()
    if 2<=len(text)<=5000 and re.search(r"[A-Za-z]",text):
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
        elif stripped.startswith("msgid "):
            msgid=_po_string(stripped[6:])
            active="msgid"
        elif stripped.startswith("msgstr "):
            active="msgstr"
        elif stripped.startswith('"') and active=="msgid" and msgid is not None:
            msgid += _po_string(stripped)
        elif not stripped:
            if msgid:
                add(rows,relative,context or f"msgid:{msgid[:80]}",msgid)
            context=""
            msgid=None
            active=None


def extract_file(path:Path,relative:str):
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
    elif ext in {".srt",".vtt"}:
        for i,block in enumerate(re.split(r"\n\s*\n",raw)):
            lines=[x.strip() for x in block.splitlines()]
            lines=[x for x in lines if x and not re.match(r"^(\d+|[\d:,. -]+-->.*|WEBVTT)$",x,re.I)]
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
            if "=" in s and ext in {".ini",".properties",".strings",".toml"}:
                k,v=s.split("=",1)
                add(rows,relative,k.strip(),v.strip().strip('"').strip("'"))
            else:
                add(rows,relative,f"line:{i+1}",s)
    return rows


def extract_folder(root:Path):
    import os
    root=Path(root)
    rows=[]
    for current, directories, files in os.walk(root):
        directories[:] = [d for d in directories if d.lower() not in {".git","__pycache__","node_modules","binaries","crashreports","logs","shadercache"}]
        for filename in files:
            p=Path(current)/filename
            if p.suffix.lower() not in EXTS:
                continue
            try:
                rows.extend(extract_file(p,str(p.relative_to(root))))
            except (OSError,ValueError):
                continue
            if len(rows)>=20000:
                break
        if len(rows)>=20000:
            break
    unique=[]
    seen=set()
    for row in rows:
        key=(row["file"],row["key"],row["text"])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique
