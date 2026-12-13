"""Local, parent-reviewed Dandy's World notes. Never writes the game reference."""
import json
import re

TOONS = """Astro|Bassie|Blot|Bobette|Boxten|Brightney|Brusha|Coal|Cocoa|Connie|Cosmo|Dandy|Dessa|Dioda|Dyle|Eclipse|Eggson|Finn|Flutter|Flyte|Gigi|Ginger|Glisten|Goob|Gourdy|Looey|Pebble|Poppy|Razzle & Dazzle|Ribecca|Rodger|Rudie|Scraps|Shelly|Shrimpo|Soulvester|Sprout|Squirm|Teagan|Tisha|Toodles|Vee|Waxwell|Yatta""".split("|")
NAMES = {name.casefold():name for name in TOONS}
NAMES["razzle and dazzle"]="Razzle & Dazzle"
AMBIGUOUS={"coal","cocoa","ginger","sprout","pebble","flutter","poppy","finn","shelly","eclipse","dandy"}
NAME = re.compile(r"(?<!\w)(?:"+"|".join(re.escape(name) for name in sorted(set(NAMES)-AMBIGUOUS,key=lambda n:(-len(n),n)))+r")(?!\w)",re.I)
WORLD = re.compile(r"\b(?:dandy[’']?s world|dandy world|gardenview|toons?|twisteds?|ichor)\b",re.I)
SOFT = re.compile(r"\b(?:favorite|favourite|plushie|that one|it|them|those)\b",re.I)
FAVORITE = re.compile(r"^(?:(?:remember|save) (?:my )?favou?rite (?:toon|dandy[’']?s world character)\s*:|my favou?rite (?:toon|character)\s+is|favou?rite (?:toon|character)\s+is)\s*(.+)$",re.I)
TOP = re.compile(r"^(?:(?:remember|save) (?:my )?top (?:dandy[’']?s world )?plushie\s*:|(?:my )?top (?:dandy[’']?s world )?plushie (?:wish )?is)\s*(.+)$",re.I)
QUERY_FAV = re.compile(r"^(?:who|what)(?:[’']s| is| was) my (?:current |saved )?favou?rite (?:toon|character)(?: in dandy[’']?s world)?[?!.]*$",re.I)
QUERY_TOP = re.compile(r"^(?:what|which)(?:[’']s| is| was) my (?:saved )?top (?:dandy[’']?s world )?plushie(?: wish)?[?!.]*$",re.I)

def topic(text,recent=()):
    if WORLD.search(text) or NAME.search(text) or TOP.match(text):
        return True
    if re.search(r"\b(?:plushie|toon)\b",text,re.I) and any(re.search(r"\b"+name+r"\b",text,re.I) for name in AMBIGUOUS):
        return True
    return bool(SOFT.search(text) and any(
        WORLD.search(line.get("content","")) or NAME.search(line.get("content",""))
        for line in list(recent)[-4:] if line.get("role")=="user"
    ))

def path_for(general):
    return general.parent/"dandys_world_test"/(general.stem+".json")

def read(path):
    try:
        data=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        data={}
    if not isinstance(data,dict):
        data={}
    favorite=data.get("favorite_toon")
    top=data.get("top_plushie")
    highlights=data.get("highlights")
    return {
        "favorite_toon":favorite if isinstance(favorite,str) and favorite in NAMES.values() else "",
        "top_plushie":top if isinstance(top,str) and len(top)<=100 else "",
        "highlights":[h for h in highlights if isinstance(h,str) and len(h)<=100][:24] if isinstance(highlights,list) else []
    }

def entry(text):
    text=text.strip()
    match=FAVORITE.fullmatch(text)
    if match:
        value=match[1].strip().rstrip(".!").casefold()
        name=NAMES.get(value)
        if name and (topic(text) or re.search(r"toon|dandy",match[0],re.I)):
            return "favorite_toon",name
    match=TOP.fullmatch(text)
    if match and (topic(match[1]) or WORLD.search(text)):
        return "top_plushie",match[1].strip().rstrip(".!")
    return None
