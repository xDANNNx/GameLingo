import json,requests,time
def translate_batch(texts,api_key,model="gemini-2.5-flash",game_context=None):
    if not api_key: raise ValueError("Gemini API key is missing.")
    context=game_context or {}; output=[""]*len(texts)
    endpoint=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    for start in range(0,len(texts),20):
        batch=texts[start:start+20]
        items=[{"id":i,"text":t} for i,t in enumerate(batch)]
        prompt=("You are a professional video game localization translator. Translate the following dialogue into natural Modern Standard Arabic. "
        f"Game: {context.get('name','unknown')}; engine: {context.get('engine','unknown')}. "
        "Preserve character names, placeholders such as {0}, %s, tags, markup, and line breaks. Maintain character voice. "
        "Return only a JSON array of objects with id and translation.\n"+json.dumps(items,ensure_ascii=False))
        response=requests.post(endpoint,params={"key":api_key},json={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.25,"responseMimeType":"application/json"}},timeout=90)
        if response.status_code!=200: raise RuntimeError(f"Gemini API {response.status_code}: {response.text[:500]}")
        try: data=json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e: raise RuntimeError(f"Gemini response parsing failed: {e}")
        for item in data:
            idx=int(item["id"])
            if 0<=idx<len(batch): output[start+idx]=str(item.get("translation","")).strip()
        if start+20<len(texts): time.sleep(.2)
    if any(not x for x in output): raise RuntimeError("Gemini returned one or more empty translations.")
    return output
