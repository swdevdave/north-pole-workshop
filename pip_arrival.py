"""Add the arrival interaction to the Pip previews, without changing the base workshop."""
import re

AVATAR = """<div class="avatar" role="img" aria-label="Pip, wearing teal" style="position:relative;overflow:hidden;flex-shrink:0"><span aria-hidden="true">&#10024;</span><canvas hidden data-portrait="0" width="120" height="140" aria-hidden="true" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center top;transform:scale(1.6);transform-origin:50% 15%"></canvas></div>"""

def once(page,before,after):
    if page.count(before)!=1:
        raise RuntimeError("Missing unique arrival marker: "+before[:90])
    return page.replace(before,after,1)

def enhance(page, personal):
    page,count=re.subn(r'<div class="avatar" aria-hidden="true">[^<]*</div>',lambda _: AVATAR,page)
    if count!=1:
        raise RuntimeError("Workshop avatar changed.")
    if not personal:
        return page
    page=once(page,"function meetElf(){","let firstDeskMessage=true;\nfunction meetElf(){")
    page,count=re.subn(r"(?m)^[ \t]*bubble\('Pip',.*\);[ \t]*$",lambda _: " firstDeskMessage=true;",page,count=1)
    if count!=1:
        raise RuntimeError("Could not remove the automatic greeting.")
    # The countdown and the conversation share a fixed upper panel. The
    # lower form is mounted once; joining only changes what sits above it.
    start=page.index('<section id="waiting"')
    close=page.index('</section>',start)+len('</section>')
    waiting=page[start:close].replace('<section id="waiting" class="panel wait"', '<div id="waiting" class="wait pip-wait-top"',1)
    waiting=waiting[:-len('</section>')]+'</div>'
    page=page[:start]+page[close:]
    marker='<section id="chat" class="panel chat" aria-labelledby="chat-title" hidden>'
    page=once(page,marker,marker.replace('aria-labelledby="chat-title"','aria-label="Pip\'s wish-list desk"')+waiting+'<div id="pip-conversation" class="pip-conversation" hidden>')
    page=once(page,'<form id="form" class="form"><label for="wish">Tell Pip a wish</label>',
        '</div><form id="form" class="form" aria-label="Message to Pip"><label for="wish">What&#39;s on your Christmas wish list?</label>')
    page,count=re.subn(r'(<input id="wish"[^>]*?placeholder=)"[^"]*"',r'\1"Tell Pip one thing you hope to get for Christmas..."',page)
    if count!=1:
        raise RuntimeError("Could not find the message composer.")
    page,count=re.subn(r'(<p class="hint" id="hint">)[^<]*',r'\1Send when you are ready. Please keep private details to yourself.',page)
    if count!=1:
        raise RuntimeError("Could not find the message hint.")
    page=once(page,'</head>',"""<style>
#chat .pip-wait-top,#chat .pip-conversation{box-sizing:border-box;height:clamp(350px,51vh,440px)}
#chat .pip-wait-top{min-height:0;padding:12px 18px;overflow:auto}
#chat .pip-conversation{display:flex;flex-direction:column}
#chat .pip-conversation[hidden],#chat .pip-wait-top[hidden]{display:none}
#chat .pip-conversation .thread{flex:1;min-height:0;max-height:none}
</style></head>""")
    page=once(page," for(const name of ['desk-lobby','waiting','chat'])$(name).hidden=route!=='desk'||name!==desk;",
        """ $('desk-lobby').hidden=route!=='desk'||desk!=='desk-lobby';
 $('chat').hidden=route!=='desk'||(desk!=='waiting'&&desk!=='chat');
 $('waiting').hidden=desk!=='waiting';
 $('pip-conversation').hidden=desk!=='chat';
 $('send').disabled=desk!=='chat'||Boolean(pending);""")
    page=once(page,"   $(name).focus();","   if(document.activeElement!==$('wish')||$('chat').hidden)$(name).focus();")
    page=once(page," if(draft){$('wish').value=draft;draft='';drawDraft()}\n show('chat');"," show('chat');")
    page=once(page,"show('waiting');tick();interval=setInterval(tick,200);",
        """if(draft&&!$('wish').value){$('wish').value=draft;draft='';drawDraft();}
 show('waiting');tick();interval=setInterval(tick,200);""")
    page=once(page,"$('form').addEventListener('submit',async e=>{\n e.preventDefault();const wish=$('wish'),send=$('send'),message=wish.value.trim();",
        """$('form').addEventListener('submit',e=>{e.preventDefault();sendWish($('wish').value.trim());});
async function sendWish(message){const first=firstDeskMessage;
 const wish=$('wish'),send=$('send');""")
    page=once(page,"const response=await fetch('/chat'", "const response=await fetch(first?'/intro':'/chat'")
    page=once(page,"  }\n});\nturn(0);drawDraft();drawRooms();","  }\n}\nturn(0);drawDraft();drawRooms();") if "  }\n});\nturn(0);drawDraft();drawRooms();" in page else once(page," }\n});\nturn(0);drawDraft();drawRooms();"," }\n}\nturn(0);drawDraft();drawRooms();")
    page=once(page,"if(current===generation)bubble('Pip',payload.reply);","if(current===generation){firstDeskMessage=false;bubble('Pip',payload.reply);}")
    page=once(page,"let firstDeskMessage=true;", """let firstDeskMessage=true, pipNudge=null, pipNudged=false, pipVisitorSent=false;
function clearPipNudge(){if(pipNudge!==null){clearTimeout(pipNudge);pipNudge=null;}}
function armPipNudge(){
 clearPipNudge();
 if(pipVisitorSent||pipNudged||desk!=='chat'||document.hidden||$('chat').hidden||$('wish').value.trim())return;
 pipNudge=setTimeout(()=>{
  pipNudge=null;
  if(pipVisitorSent||pipNudged||desk!=='chat'||document.hidden||$('chat').hidden||$('wish').value.trim())return;
  pipNudged=true;firstDeskMessage=false;
  bubble('Pip',"Hey, I'm Pip! I'm one of Santa's elves. I used to test sleds, but after a little cocoa-cart incident, I got a desk. Got a Christmas wish you want to tell me about?");
 },15000);
}
function naturalPipDelay(text){
 const words=String(text).trim().split(/\\s+/).filter(Boolean).length;
 const wordsPerMinute=70;
 return Math.min(16000,Math.max(1600,Math.round(words*60000/wordsPerMinute)));
}
function pipBubbles(text){
 const output=[];
 for(const paragraph of text.trim().split(/\\n[ \\t]*\\n/)){
  const words=paragraph.trim().split(/\\s+/).filter(Boolean);
  for(let i=0;i<words.length;){
   let end=Math.min(i+22,words.length);
   if(end<words.length){
    for(let j=end;j>=i+9;j--){
     if(/[.!?]["')]*$/.test(words[j-1])){end=j;break;}
    }
   }
   output.push(words.slice(i,end).join(' '));
   i=end;
  }
 }
 return output;
}
$('wish').addEventListener('input',armPipNudge);
document.addEventListener('visibilitychange',armPipNudge);
window.addEventListener('hashchange',armPipNudge);""")
    page=once(page," firstDeskMessage=true;"," firstDeskMessage=true;pipNudged=false;pipVisitorSent=false;")
    page=once(page," show('chat');"," show('chat');armPipNudge();")
    page=once(page,"function returnToDoor(){","function returnToDoor(){clearPipNudge();")
    page=once(page,"if(!message||pending||$('chat').hidden)return;","if(!message||pending||$('chat').hidden)return;\n pipVisitorSent=true;clearPipNudge();const typedSince=performance.now();")
    page=once(page,"let firstDeskMessage=true, pipNudge=null","let pipHistory=[];let firstDeskMessage=true, pipNudge=null")
    page=once(page,"firstDeskMessage=true;pipNudged=false;pipVisitorSent=false;","firstDeskMessage=true;pipNudged=false;pipVisitorSent=false;pipHistory=[];")
    page=once(page,"function returnToDoor(){clearPipNudge();","function returnToDoor(){pipHistory=[];clearPipNudge();")
    page=once(page,"JSON.stringify({message})","JSON.stringify({message,history:pipHistory})")
    page=once(page,"   await new Promise(resolve=>setTimeout(resolve,typingDelay(payload.reply)));\n   if(current===generation){firstDeskMessage=false;bubble('Pip',payload.reply);}",
        """   const parts=pipBubbles(payload.reply);
   for(const [index,part] of parts.entries()){
    const elapsed=index===0?performance.now()-typedSince:0;
    await new Promise(resolve=>setTimeout(resolve,Math.max(0,naturalPipDelay(part)-elapsed)));
    if(current!==generation||controller.signal.aborted)return;
    bubble('Pip',part);
   }
   firstDeskMessage=false;
   pipHistory=[...pipHistory,{user:message,pip:Array.from(payload.reply.trim()).slice(0,1200).join('')}].slice(-500);""")
    return page
