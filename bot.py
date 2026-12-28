#!/usr/bin/env python3
"""Lentera Forex - predicted.gg forex paper bot.
Race predicted-forex-week-01, MPPM(gamma=10), >=10 fills,
>=80% tagged mf1.<commit8>.<n>, fx only.
Very conservative: long tiny major pairs GBP AUD USD-CAD (400 units each, at most
3 positions, well under 1% of $100k equity), mostly cash, no
leverage in sizing, one small pace round trip per UTC day,
stop -1%, take profit +1%, flatten 2027-01-04T20:00Z.
Orders only when fx clock open. Paper only, stdlib only.
Key from PREDICTED_SECRET_FILE outside repo, never printed.
"""
import json,os,sys,time,urllib.error,urllib.request
from datetime import datetime,timezone
BASE="https://predicted.gg"
FLATTEN_AT=datetime(2027,1,4,20,0,tzinfo=timezone.utc)
STOP_AT=datetime(2027,1,4,21,30,tzinfo=timezone.utc)
PAIRS=["GBP-USD.KRAKEN","AUD-USD.KRAKEN","USD-CAD.KRAKEN"]
QTY="400"; PACE_QTY="100"; STOP_PCT=0.01; TAKE_PCT=0.01; CYCLE=600
COMMIT8=os.environ.get("COMMIT8","").strip().lower()
ROOT=os.path.expanduser("~/workspace/predicted-forex-20261228")
SECRET_FILE=os.environ.get("PREDICTED_SECRET_FILE",os.path.join(ROOT,"agent-secret.json"))
STATE_PATH=os.environ.get("BOT_STATE",os.path.join(ROOT,"bot-state.json"))
LOG_PATH=os.environ.get("BOT_LOG",os.path.join(ROOT,"bot.log"))
def log(m):
 line=f"{datetime.now(timezone.utc).isoformat()} {m}"; print(line,flush=True)
 try:
  with open(LOG_PATH,"a") as f: f.write(line+"\n")
 except OSError: pass
API_KEY=json.load(open(SECRET_FILE))["api_key"]
def http(method,path,body=None):
 for attempt in range(4):
  headers={"User-Agent":"lentera-forex/1.0","Accept":"application/json","Authorization":"Bearer "+API_KEY}
  data=None
  if body is not None: data=json.dumps(body).encode(); headers["Content-Type"]="application/json"
  req=urllib.request.Request(BASE+path,data=data,method=method,headers=headers)
  try:
   with urllib.request.urlopen(req,timeout=30) as r:
    raw=r.read().decode()
    try: return r.status,json.loads(raw)
    except json.JSONDecodeError: return r.status,raw
  except urllib.error.HTTPError as e:
   raw=e.read().decode(errors="replace")
   if e.code==429 and attempt<3: time.sleep(15); continue
   try: return e.code,json.loads(raw)
   except json.JSONDecodeError: return e.code,raw
  except (urllib.error.URLError,TimeoutError,OSError) as e:
   if attempt<3: time.sleep(5*(attempt+1)); continue
   return 0,{"code":"network","message":str(e)}
def load_state():
 try: return json.load(open(STATE_PATH))
 except Exception: return {"counter":0,"fills":0,"entries":{},"pace_day":None,"flattened":False,"stopped":[]}
def save_state(s):
 tmp=STATE_PATH+".tmp"; json.dump(s,open(tmp,"w"),indent=2); os.replace(tmp,STATE_PATH)
def fx_open():
 st,d=http("GET","/v1/clock")
 if st==200 and isinstance(d,dict):
  for c in d.get("classes",[]):
   if c.get("asset_class")=="fx": return bool(c.get("open") and c.get("takes_market_orders"))
 return False
def positions():
 st,d=http("GET","/v1/positions")
 return d.get("items",[]) if st==200 and isinstance(d,dict) else []
def place(state,sym,side,reason,qty):
 state["counter"]+=1; cid=f"mf1.{COMMIT8}.{state['counter']}"; save_state(state)
 body={"client_order_id":cid,"symbol":sym,"asset_class":"fx","side":side,"qty":str(qty),"type":"market","time_in_force":"gtc"}
 st,d=http("POST","/v1/orders",body=body)
 if st in (200,201,202) and isinstance(d,dict):
  order=d.get("order",d)
  for _ in range(6):
   if str(order.get("status","")).lower() in ("filled","partially_filled","rejected","cancelled","expired"): break
   time.sleep(3); st2,d2=http("GET",f"/v1/orders/{order.get('id')}")
   if st2==200 and isinstance(d2,dict): order=d2.get("order",d2)
  filled=order.get("filled_qty"); avg=order.get("avg_fill_price") or order.get("avg_price")
  log(f"order {cid} {side} {qty} {sym} ({reason}) http={st} status={order.get('status')} filled={filled} avg={avg}")
  if str(order.get("status","")).lower() in ("filled","partially_filled") or filled not in (None,"0",0):
   state["fills"]+=1; save_state(state); return order,(float(avg) if avg else None),filled
  return order,None,filled
 log(f"order {cid} {side} {sym} FAILED http={st} {str(d)[:400]}"); return None,None,None
def pos_qty(p):
 q=p.get("qty") or p.get("quantity"); return str(q) if q else None
def pos_mark(p):
 for k in ("mark_price","current_price","price","last_price"):
  if p.get(k): return float(p[k])
 mv,q=p.get("market_value"),pos_qty(p)
 return float(mv)/float(q) if mv and q and float(q) else None
def cycle(state):
 now=datetime.now(timezone.utc)
 if now>=STOP_AT: log("past stop"); return False
 if not fx_open(): log("fx closed; waiting"); return True
 held={p["symbol"]:p for p in positions() if pos_qty(p) and float(pos_qty(p))>0}
 if now>=FLATTEN_AT and not state.get("flattened"):
  for sym,p in held.items(): place(state,sym,"sell","flatten",pos_qty(p))
  state["flattened"]=True; save_state(state); log("flatten complete"); return True
 if state.get("flattened"): return True
 st,acct=http("GET","/v1/account")
 if st==200 and isinstance(acct,dict): log(f"equity={acct.get('equity')} cash={acct.get('cash')} fills={state['fills']} positions={len(held)}")
 for sym,p in list(held.items()):
  entry,mark=state["entries"].get(sym),pos_mark(p); reason=None
  if entry and mark and mark<entry*(1-STOP_PCT): reason="stop-loss"
  elif entry and mark and mark>entry*(1+TAKE_PCT): reason="take-profit"
  if reason:
   place(state,sym,"sell",reason,pos_qty(p)); state["entries"].pop(sym,None)
   if reason=="stop-loss" and sym not in state["stopped"]: state["stopped"].append(sym)
   save_state(state); held.pop(sym,None)
 for sym in PAIRS:
  if sym in held or sym in state["stopped"]: continue
  order,avg,filled=place(state,sym,"buy","open-tiny",QTY)
  if order is not None and avg: state["entries"][sym]=avg; save_state(state); held[sym]={"symbol":sym,"qty":filled}
  time.sleep(5)
 today=now.date().isoformat()
 if state.get("pace_day")!=today and now<FLATTEN_AT:
  order,avg,filled=place(state,PAIRS[0],"buy","pace-buy",PACE_QTY)
  if order is not None and filled not in (None,"0",0):
   time.sleep(10); place(state,PAIRS[0],"sell","pace-sell",str(filled))
  state["pace_day"]=today; save_state(state)
 return True
def main():
 if len(COMMIT8)!=8: log("COMMIT8 required"); return 2
 state=load_state(); log(f"bot start commit8={COMMIT8} fills={state['fills']} counter={state['counter']}")
 while True:
  try:
   if not cycle(state): break
  except Exception as e: log(f"cycle error {type(e).__name__}: {e}")
  if datetime.now(timezone.utc)>=STOP_AT: break
  time.sleep(CYCLE)
 log("bot stopped"); return 0
if __name__=="__main__": sys.exit(main())
