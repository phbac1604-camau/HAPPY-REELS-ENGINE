# -*- coding: utf-8 -*-
"""Lập lịch bền vững SQLite; mặc định dry-run. Không chứa thông tin xác thực.
Adapter do hệ thống triển khai cung cấp: schedule_reel(job), reconcile_reel(job),
collect_insights(), analyze_trends(), replenish(), learn(), report().
"""
import argparse, hashlib, importlib, json, sqlite3, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo('Asia/Ho_Chi_Minh')
ROOT = Path(__file__).resolve().parent
SLOTS = ('06:30','11:30','19:30')
PAGES = ('dieumayman68','tienbuoc68','longbieton68','songthuannhip68','dieutuyetvoi168','thiennhien68')
TASKS = {'04:00':'collect_insights','04:30':'analyze_trends','05:00':'replenish','21:30':'learn','22:00':'report'}

def now(): return datetime.now(TZ)
def stamp(dt): return dt.isoformat(timespec='seconds')
def load(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def emit(value): print(json.dumps(value,ensure_ascii=False,default=str),flush=True)
def digest(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

class Scheduler:
    def __init__(self, db, config, live=False):
        self.cfg=config; self.live=live
        self.db=sqlite3.connect(db,timeout=30)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS reels(
          id TEXT PRIMARY KEY,page TEXT NOT NULL,page_id TEXT NOT NULL,at TEXT NOT NULL,
          video TEXT NOT NULL,caption TEXT NOT NULL,sha TEXT NOT NULL UNIQUE,
          state TEXT NOT NULL DEFAULT 'ready',remote_id TEXT,error TEXT,
          UNIQUE(page,at));
          CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,state TEXT NOT NULL,error TEXT);''')
        self.adapter=None
        if live:
            if not config.get('live_enabled'): raise ValueError('Cấu hình chưa cho phép live.')
            self.adapter=importlib.import_module(config['adapter_module'])
    def page(self,slug): return self.cfg['pages'].get(slug,{})
    def ingest(self,path):
        data=load(path); items=data if isinstance(data,list) else data['items']
        with self.db:
            for x in items:
                page=x['page']; p=self.page(page)
                if page not in PAGES or not p.get('page_id'): raise ValueError(f'Chưa xác minh Page ID: {page}')
                if x.get('quality_passed') is not True: raise ValueError('Video chưa đạt QC')
                at=datetime.fromisoformat(x['publish_at'])
                if at.tzinfo is None: raise ValueError('publish_at phải có múi giờ')
                at=at.astimezone(TZ)
                if at.strftime('%H:%M') not in SLOTS or at.second or at.microsecond: raise ValueError('Sai khung giờ')
                if at <= now(): raise ValueError('Không nhận lịch quá khứ')
                v=(Path(path).resolve().parent/x['video']).resolve()
                if not v.is_file() or v.suffix.lower()!='.mp4': raise ValueError('Thiếu MP4')
                key=f'{page}:{stamp(at)}'; sha=digest(v)
                old=self.db.execute('SELECT sha,page_id,caption FROM reels WHERE id=?',(key,)).fetchone()
                if old:
                    if (old['sha'],old['page_id'],old['caption'])!=(sha,str(p['page_id']),x['caption']): raise ValueError('Lịch đã tồn tại với nội dung khác')
                    continue
                self.db.execute('INSERT INTO reels(id,page,page_id,at,video,caption,sha) VALUES(?,?,?,?,?,?,?)',(key,page,str(p['page_id']),stamp(at),str(v),x['caption'],sha))
    def set_state(self,key,state,remote=None,error=None):
        with self.db: self.db.execute('UPDATE reels SET state=?,remote_id=COALESCE(?,remote_id),error=? WHERE id=?',(state,remote,error,key))
    def queue(self):
        t=now(); horizon=t+timedelta(hours=int(self.cfg.get('reserve_hours',48)))
        rows=self.db.execute("SELECT * FROM reels WHERE state IN ('ready','sending','uncertain') AND at<=? ORDER BY at",(stamp(horizon),)).fetchall()
        for r in rows:
            j=dict(r); p=self.page(j['page']); at=datetime.fromisoformat(j['at'])
            if not p.get('enabled'): continue
            if str(p.get('page_id'))!=j['page_id']: emit({'blocked':j['id'],'reason':'Page ID changed'}); continue
            if not self.live: emit({'dry_run':j['id'],'state':j['state']}); continue
            if j['state'] in ('sending','uncertain'):
                # Không gửi lại nếu chưa xác minh kết quả lần trước.
                try:
                    result=self.adapter.reconcile_reel(j)
                    if result.get('state') in ('scheduled','published') and result.get('remote_id'):
                        self.set_state(j['id'],result['state'],str(result['remote_id']))
                    else: emit({'manual_review':j['id']})
                except Exception: emit({'manual_review':j['id']})
                continue
            if at<t+timedelta(minutes=int(self.cfg.get('minimum_lead_minutes',30))):
                self.set_state(j['id'],'missed',error='Không đủ thời gian đặt lịch trước'); continue
            if not Path(j['video']).is_file() or digest(j['video'])!=j['sha']:
                self.set_state(j['id'],'blocked',error='Video thiếu hoặc đã thay đổi'); continue
            with self.db:
                claimed=self.db.execute("UPDATE reels SET state='sending' WHERE id=? AND state='ready'",(j['id'],)).rowcount
            if not claimed: continue
            try:
                result=self.adapter.schedule_reel(j)
                if result.get('state')!='scheduled' or not result.get('remote_id'): raise RuntimeError('Meta chưa xác nhận lịch')
                self.set_state(j['id'],'scheduled',str(result['remote_id']))
            except Exception as e:
                self.set_state(j['id'],'uncertain',error=type(e).__name__)
                emit({'manual_review':j['id']})
    def task(self,name,date):
        if name not in TASKS.values(): raise ValueError('Tác vụ không hợp lệ')
        key=f'{date}:{name}'
        if not self.live: emit({'dry_run_task':key}); return
        with self.db:
            claimed=self.db.execute('INSERT OR IGNORE INTO tasks VALUES(?,?,NULL)',(key,'running')).rowcount
        if not claimed: return
        try:
            result=getattr(self.adapter,name)()
            if result is not True: raise RuntimeError('Adapter chưa xác nhận thành công')
            state,error='done',None
        except Exception as e: state,error='review',type(e).__name__
        with self.db: self.db.execute('UPDATE tasks SET state=?,error=? WHERE id=?',(state,error,key))
        emit({'task':key,'state':state})
    def tick(self):
        t=now()
        for hhmm,name in TASKS.items():
            h,m=map(int,hhmm.split(':')); due=t.replace(hour=h,minute=m,second=0,microsecond=0)
            if due<=t<due+timedelta(minutes=15): self.task(name,t.date())
        self.queue()
    def status(self):
        t=now(); days=int(self.cfg.get('reserve_hours',48))
        for page in PAGES:
            p=self.page(page)
            rows=self.db.execute("SELECT state,COUNT(*) n FROM reels WHERE page=? AND at>=? AND at<=? GROUP BY state",(page,stamp(t),stamp(t+timedelta(hours=days)))).fetchall()
            counts={r['state']:r['n'] for r in rows}
            target=sum(1 for d in range(4) for slot in SLOTS if t<datetime.fromisoformat(f'{t.date()+timedelta(days=d)}T{slot}:00+07:00')<=t+timedelta(hours=days))
            emit({'page':page,'enabled':bool(p.get('enabled')),'target':target,'counts':counts,'missing_confirmed':max(0,target-counts.get('scheduled',0))})

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config',default=str(ROOT/'scheduler_config.json')); ap.add_argument('--db',default=str(ROOT/'scheduler.sqlite3')); ap.add_argument('--live',action='store_true')
    sub=ap.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('ingest'); i.add_argument('manifest')
    for name in ('queue','tick','run','status'): sub.add_parser(name)
    a=sub.add_parser('task'); a.add_argument('name',choices=list(TASKS.values()))
    args=ap.parse_args(); s=Scheduler(args.db,load(args.config),args.live)
    if args.cmd=='ingest': s.ingest(args.manifest)
    elif args.cmd=='task': s.task(args.name,now().date())
    elif args.cmd=='run':
        while True: s.tick(); time.sleep(60)
    else: getattr(s,args.cmd)()
if __name__=='__main__': main()
