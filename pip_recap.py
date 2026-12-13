"""Bounded, temporary recall for one workshop conversation. No storage."""
from collections import Counter
import re

MAX_EXCHANGES=500
RECENT_CHARS=9000
RECENT_PAIRS=24
NOTE_CHARS=3200
IMPORTANT=re.compile(r"\b(favou?rite|most important|means a lot|really (?:love|like|want|enjoy)|top wish|number one|please remember|wish most|care most|special to me|wish for|decided|changed my mind|at the top of my list)\b",re.I)
PRIVATE=re.compile(r"\b(address|school|phone|password|passcode|log[ -]?in|my (?:real |full |last )?name|I live|my age|years old|birthday|secret|email)\b|@|\b(?:\d[ ().-]*){7,}\b",re.I)
COMMON=set("about again almost another answer become because before being bring character characters christmas could doing every favorite favourite found from going great have having please really remember right said santa should something their them there these thing think time today tonight very want wanted what when where which while will wish with would your also like love liked loved enjoy enjoyed important much more most same".split())

def words(text):
    return set(re.findall(r"\b[a-z][a-z'-]{3,}\b",text.casefold()))-COMMON

def pick_context(history):
    pairs=[(history[i],history[i+1]) for i in range(0,len(history),2)]
    split=len(pairs)
    cost=0
    for user,pip in reversed(pairs):
        n=len(user["content"])+len(pip["content"])+40
        if cost+n>RECENT_CHARS or len(pairs)-split>=RECENT_PAIRS:
            break
        cost+=n
        split-=1
    recent=history[split*2:]
    if split==0:
        return recent,[]
    all_user=[pair[0]["content"] for pair in pairs]
    frequency=Counter(token for line in all_user if not PRIVATE.search(line) for token in words(line))
    ranked=[]
    for i,line in enumerate(all_user[:split]):
        # A conservative privacy filter applies to recap selection, not a full detector.
        if PRIVATE.search(line):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+",line):
            sentence=" ".join(sentence.split())
            if not 5<=len(sentence)<=260 or sentence.endswith("?"):
                continue
            repeat=max((frequency[w] for w in words(sentence)),default=0)
            important=bool(IMPORTANT.search(sentence))
            if important or repeat>=2:
                ranked.append((int(important),min(repeat,8),i,sentence))
    notes,seen=[],set()
    length=0
    for _,_,_,sentence in sorted(ranked,reverse=True):
        k=sentence.casefold().rstrip(".! ")
        if k in seen:
            continue
        if length+len(sentence)>NOTE_CHARS:
            continue
        notes.append(sentence)
        seen.add(k)
        length+=len(sentence)
        if len(notes)>=20:
            break
    return recent,notes
