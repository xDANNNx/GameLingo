from pathlib import Path
import csv,json,re,xml.etree.ElementTree as ET
EXTS={".txt",".srt",".vtt",".ass",".ssa",".csv",".tsv",".json",".xml",".ini",".po",".yaml",".yml",".loc",".strings",".properties",".toml"}
def add(rows,file,key,text):
    text=str(text).strip()
    if 2<=len(text)<=5000 and re.search(r"[A-Za-z]",text): rows.append({"file":file,"key":str(key),"text":text})
def walk_json(obj,prefix=""):
    out=[]
    if isinstance(obj,dict):
        for k,v in obj.items(): out.extend(walk_json(v,f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj,list):
        for i,v in enumerate(obj): out.extend(walk_json(v,f"{prefix}[{i}]"))
    elif isinstance(obj,str): out.append((prefix,obj))
    return out
def extract_file(path:Path,relative:str):
    if path.stat().st_size>4_000_000: return []
    raw=path.read_text(encoding="utf-8-sig",errors="replace"); ext=path.suffix.lower(); rows=[]
    if ext==".json":
        try:
            for k,v in walk_json(json.loads(raw)): add(rows,relative,k,v)
        except Exception: pass
    elif ext==".xml":
        try:
            for i,node in enumerate(ET.fromstring(raw).iter()):
                if node.text: add(rows,relative,node.attrib.get("id",i),node.text)
        except Exception: pass
    elif ext in {".srt",".vtt"}:
        for i,block in enumerate(re.split(r"\n\s*\n",raw)):
            lines=[x.strip() for x in block.splitlines()]
            lines=[x for x in lines if x and not re.match(r"^(\d+|[\d:,. -]+-->.*|WEBVTT)$",x,re.I)]
            add(rows,relative,f"subtitle:{i}"," ".join(lines))
    elif ext in {".ass",".ssa"}:
        for i,line in enumerate(raw.splitlines()):
            if line.lower().startswith("dialogue:"):
                parts=line.split(",",9)
                if len(parts)==10: add(rows,relative,f"dialogue:{i}",re.sub(r"\{[^}]*\}","",parts[9]).replace(r"\N"," "))
    else:
        for i,line in enumerate(raw.splitlines()):
            s=line.strip()
            if not s or s.startswith(("#",";","//","[")): continue
            if "=" in s and ext in {".ini",".properties",".strings",".toml"}:
                k,v=s.split("=",1); add(rows,relative,k.strip(),v.strip().strip('"').strip("'"))
            else: add(rows,relative,f"line:{i+1}",s)
    return rows
def extract_folder(root:Path):
    rows=[]
    for p in Path(root).rglob("*"):
        if p.is_file() and p.suffix.lower() in EXTS:
            try: rows.extend(extract_file(p,str(p.relative_to(root))))
            except (OSError,ValueError): pass
        if len(rows)>=20000: break
    unique=[]; seen=set()
    for r in rows:
        k=(r["file"],r["key"],r["text"])
        if k not in seen: seen.add(k); unique.append(r)
    return unique
