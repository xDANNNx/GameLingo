from pathlib import Path
import json,csv,datetime
def export_catalog(records,translations,destination,game_info):
    name=(game_info.get("name") or "Game").replace("/","_").replace("\\","_")
    folder=Path(destination)/(name+"_GameLingo")
    folder.mkdir(parents=True,exist_ok=True)
    entries=[]
    for i,r in enumerate(records):
        entries.append({"file":r["file"],"key":r["key"],"source":r["text"],"translation":translations.get(i,"")})
    payload={"app":"GameLingo","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"game":game_info,"entries":entries}
    (folder/"translation_catalog.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    with (folder/"translation_catalog.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["file","key","source","translation"]); writer.writeheader()
        for e in entries: writer.writerow(e)
    (folder/"README.txt").write_text("Catalog export only. Original game files were not modified. Engine-specific patch installation is not included.",encoding="utf-8")
    return folder
