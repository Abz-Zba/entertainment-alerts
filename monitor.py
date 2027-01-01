"""RSS to Telegram. Python standard library only."""
import argparse, concurrent.futures, datetime as dt, difflib, email.utils, hashlib
import html, json, os, re, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state.json"
FEEDS = ROOT / "feeds.json"
NOW = dt.datetime.now(dt.timezone.utc)
MAX_AGE = dt.timedelta(days=7)
ATOM = "{http://www.w3.org/2005/Atom}"
NEG = re.compile(r"\b(review|reaction|rumou?rs?|gossip|box office|collection[s]?|controversy|divorce|wedding|birthday|interview|fan theory|leak(?:ed)?|piracy|prediction[s]?|salary|net worth|arrested|recap|explained|ending explained|fan[- ]made|concept trailer|trailer breakdown|trailer reaction|behind the scenes|making of|lyric video|lyrical|video song)\b", re.I)
RULES = [
 ("Trailer", r"\b(?:official\s+)?trailer\b"),
 ("Teaser", r"\bteaser\b"),
 ("Poster / first look", r"\b(?:poster|first look|key visual)\b"),
 ("OTT release", r"\b(?:OTT (?:release|premiere|debut)|digital (?:premiere|release)|now streaming|streaming now|available to stream|streaming on|watch online|where to watch)\b"),
 ("Episode release", r"\b(?:episode\s*(?:\d+|premiere|release)|ep\.?\s*\d+)\b"),
 ("Series / season", r"\b(?:new season|season\s*\d+|series premiere|anime premiere|new series)\b"),
 ("Movie release", r"\b(?:release date|theatrical release|in theatres|in theaters|film premiere|movie premiere|releases today|released today)\b"),
]
FUTURE = re.compile(r"\b(?:release date|when (?:and where|to)|set to|will (?:release|premiere|stream|arrive|be released)|upcoming|coming (?:soon|to)|announced|to (?:release|premiere|stream)|schedule|expected|drops? on|releases? on|premieres? on)\b",re.I)
ACTUAL = re.compile(r"\b(?:now streaming|streaming now|now available|out now|released today|now playing|in theatres now|in theaters now|premiered|has released|is streaming)\b",re.I)

def clean(s):
 return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def classify(title, official=False, source=""):
 if NEG.search(title): return None
 for kind,pattern in RULES:
  if re.search(pattern,title,re.I):
   if official and kind not in ("Trailer","Teaser","Poster / first look"): continue
   if kind=="Episode release" and not re.search(r"\b(?:release|premiere|stream|watch|air|out now|available|date|today)\w*\b",title,re.I):continue
   status="Announcement / planned" if FUTURE.search(title) else ("Reported available" if ACTUAL.search(title) else "New update")
   if official and status!="Announcement / planned": status="Official upload"
   return kind,status
 if source=="IMP Awards Posters":return "Poster / first look","New poster listing"
 return None

def parse_date(s):
 if not s:return None
 try:
  d=email.utils.parsedate_to_datetime(s)
 except (TypeError,ValueError):
  try:d=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
  except (TypeError,ValueError):return None
 return d.replace(tzinfo=dt.timezone.utc) if d.tzinfo is None else d.astimezone(dt.timezone.utc)

def fetch(feed):
 req=urllib.request.Request(feed["url"],headers={"User-Agent":"EntertainmentAlertsRSS/1.0","Accept":"application/rss+xml,application/atom+xml,application/xml,text/xml,*/*"})
 with urllib.request.urlopen(req,timeout=12) as r:
  data=r.read(5_000_001)
 if len(data)>5_000_000:raise ValueError("feed too large")
 root=ET.fromstring(data)
 if root.tag.rsplit("}",1)[-1] not in ("rss","feed","RDF"):raise ValueError("not RSS/Atom")
 result=[]
 for node in root.findall(".//item")+root.findall(".//"+ATOM+"entry"):
  def value(*names):
   for n in names:
    v=node.findtext(n)
    if v:return v
   return ""
  title=clean(value("title",ATOM+"title"))
  link=value("link")
  if not link:
   for n in node.findall(ATOM+"link"):
    if n.get("rel","alternate")=="alternate":
     link=n.get("href","");break
  if urllib.parse.urlsplit(link).scheme not in ("http","https") or not title:continue
  src=node.findtext("source") or feed["name"]
  if "Google News" in feed["name"] or "release headlines" in feed["name"]:
   if title.endswith(" - "+src):title=title[:-len(src)-3]
  date=parse_date(value("pubDate",ATOM+"published",ATOM+"updated","date","{http://purl.org/dc/elements/1.1/}date"))
  result.append(dict(title=title,link=link,date=date,source=src,category=feed["category"],feed=feed["name"],official="official YouTube" in feed["name"]))
 return result

def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def norm(title):
 t=unicodedata.normalize("NFKC",title).casefold()
 t=re.sub(r"\b(?:official|video|hd|4k|watch|here|new|released|release|unveiled|drops|launched|out now|trailer|teaser|poster|first look|key visual)\b"," ",t)
 return " ".join(re.findall(r"\w+",t))
def canonical(link):
 p=urllib.parse.urlsplit(link)
 query=urllib.parse.urlencode([(k,v) for k,v in urllib.parse.parse_qsl(p.query) if not k.startswith("utm_") and k not in ("fbclid","gclid")])
 return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path.rstrip("/"),query,""))
def identity(item):return digest(canonical(item["link"]))
def duplicate(item,kind,status,alerts):
 name=norm(item["title"])
 if not name:return False
 for old in alerts:
  if old["kind"]!=kind:continue
  if kind not in ("Trailer","Teaser","Poster / first look") and old["status"]!=status:continue
  other=old["title"]
  if name==other:return True
  # Preserve episode/season numbers; conservative fuzzy matching.
  if re.findall(r"\d+",name)!=re.findall(r"\d+",other):continue
  if len(name)>18 and len(other)>18 and difflib.SequenceMatcher(None,name,other).ratio()>=.88:return True
 return False

def telegram(message):
 token=os.environ.get("TELEGRAM_BOT_TOKEN","")
 chat=os.environ.get("TELEGRAM_CHAT_ID","")
 if not token or not chat:raise RuntimeError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID secrets")
 payload=json.dumps({"chat_id":chat,"text":message[:4000],"disable_web_page_preview":False}).encode()
 request=urllib.request.Request("https://api.telegram.org/bot"+token+"/sendMessage",data=payload,headers={"Content-Type":"application/json"})
 try:
  with urllib.request.urlopen(request,timeout=20) as r:
   if not json.load(r).get("ok"):raise ValueError("Telegram rejected message")
 except Exception as exc:
  # URLs can contain tokens: never print exception text.
  raise RuntimeError("Telegram send failed: "+type(exc).__name__) from None

def save(state):
 temp=STATE.with_suffix(".tmp")
 temp.write_text(json.dumps(state,ensure_ascii=False,separators=(",",":"))+"\n")
 temp.replace(STATE)

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--test",action="store_true")
 parser.add_argument("--dry-run",action="store_true")
 args=parser.parse_args()
 if args.test:telegram("✅ Entertainment Alerts connected! Your Telegram is ready.");return
 if not args.dry_run and not all(os.environ.get(k) for k in ("TELEGRAM_BOT_TOKEN","TELEGRAM_CHAT_ID")):raise RuntimeError("Configure both Telegram secrets first.")
 feeds=json.loads(FEEDS.read_text())
 state=json.loads(STATE.read_text()) if STATE.exists() else {"initialized":[],"seen":{},"alerts":[]}
 cutoff=NOW.timestamp()-30*86400
 state["seen"]={k:v for k,v in state["seen"].items() if v>cutoff}
 state["alerts"]=[a for a in state["alerts"] if a["time"]>cutoff]
 def safe(f):
  try:return f,fetch(f)
  except Exception as exc:
   print(f"Feed unavailable: {f['name']} ({type(exc).__name__})");return f,None
 with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool: batches=list(pool.map(safe,feeds))
 pending=[]
 good=0
 for feed,items in batches:
  if items is None:continue
  good+=1
  key=digest(feed["url"])
  fresh=key not in state["initialized"]
  if fresh:state["initialized"].append(key)
  for item in items:
   iid=identity(item)
   if iid in state["seen"]:continue
   c=classify(item["title"],item["official"],item["source"])
   if fresh or not c or (item["date"] and NOW-item["date"]>MAX_AGE):
    state["seen"][iid]=NOW.timestamp()
    if fresh and c and not duplicate(item,*c,state["alerts"]):
     state["alerts"].append(dict(title=norm(item["title"]),kind=c[0],status=c[1],time=NOW.timestamp()))
    continue
   pending.append((item,c))
 if not good:raise RuntimeError("All RSS sources unavailable.")
 pending.sort(key=lambda p:p[0]["date"] or NOW)
 sent=0
 try:
  for item,(kind,status) in pending:
   iid=identity(item)
   if iid in state["seen"]:continue
   if duplicate(item,kind,status,state["alerts"]):
    state["seen"][iid]=NOW.timestamp();continue
   if sent>=15:break
   message=f"🎬 {kind} | {item['category']}\n\n{item['title']}\n\n{status}\nSource: {item['source']}\n{item['link']}"
   if args.dry_run:print(message)
   else:telegram(message)
   state["seen"][iid]=NOW.timestamp()
   state["alerts"].append(dict(title=norm(item["title"]),kind=kind,status=status,time=NOW.timestamp()))
   sent+=1
   if not args.dry_run:time.sleep(.4)
 finally:
  if not args.dry_run:save(state)
 print(f"Healthy feeds: {good}/{len(feeds)}; alerts: {sent}; queued candidates: {len(pending)}")
if __name__=="__main__":main()
