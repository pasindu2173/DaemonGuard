import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import time
import threading
import queue
from collector import Collector
from engine import classify
from actions import terminate, end_group
from grouping import groups, group_key
import database

class App:
    def __init__(self, root):
        self.root = root
        root.title('DaemonGuard 2.6 | Resource Monitor')
        root.geometry('1240x800'); root.minsize(850,600)
        self.collector = Collector(); self.rows = []; self.metrics = {}; self.last_log = 0; self.logs=[]
        self.view=tk.StringVar(value='Applications'); self.search=tk.StringVar(); self.risk=tk.StringVar(value='All'); self.threshold=tk.IntVar(value=70); self.paused=tk.BooleanVar(); self.dark=tk.BooleanVar(value=True)
        self.style=ttk.Style(); self.style.theme_use('clam')
        self.header=ttk.Frame(root,padding=18); self.header.pack(fill='x')
        ttk.Label(self.header,text='DaemonGuard',font=('Segoe UI',24,'bold')).pack(side='left')
        ttk.Label(self.header,text='  /  SYSTEM RESOURCE MONITOR').pack(side='left')
        ttk.Checkbutton(self.header,text='Dark mode',variable=self.dark,command=self.theme).pack(side='right')
        self.cards=ttk.Frame(root,padding=(18,0,18,12)); self.cards.pack(fill='x'); self.values=[]
        for title in ['SYSTEM CPU','SYSTEM MEMORY','PROCESSES','REVIEW CANDIDATES']:
            f=ttk.Frame(self.cards,padding=14,style='Card.TFrame'); f.pack(side='left',expand=True,fill='both',padx=4)
            ttk.Label(f,text=title,style='Card.TLabel').pack(anchor='w'); v=ttk.Label(f,text='—',font=('Segoe UI',23,'bold'),style='Card.TLabel'); v.pack(anchor='w'); self.values.append(v)
        self.tabs=ttk.Notebook(root); self.tabs.pack(fill='both',expand=True,padx=22,pady=(0,10))
        live=ttk.Frame(self.tabs,padding=12); hist=ttk.Frame(self.tabs,padding=12); about=ttk.Frame(self.tabs,padding=18)
        self.tabs.add(live,text='Live processes'); self.tabs.add(hist,text='History'); self.tabs.add(about,text='Scoring & safety')
        bar=ttk.Frame(live); bar.pack(fill='x',pady=(0,10))
        ttk.Combobox(bar,textvariable=self.view,values=['Applications','All processes','Protected'],state='readonly',width=15).pack(side='left',padx=(0,10)); ttk.Label(bar,text='Search').pack(side='left'); ttk.Entry(bar,textvariable=self.search,width=23).pack(side='left',padx=8)
        ttk.Combobox(bar,textvariable=self.risk,values=['All','High','Medium','Low','Sampling','Protected'],state='readonly',width=12).pack(side='left')
        ttk.Checkbutton(bar,text='Pause',variable=self.paused).pack(side='right'); ttk.Button(bar,text='Export CSV',command=self.export).pack(side='right',padx=6)
        frame=ttk.Frame(live); frame.pack(fill='both',expand=True)
        cols=('pid','name','cpu','ram','score','level','protection'); self.table=ttk.Treeview(frame,columns=cols,show='tree headings',selectmode='browse')
        self.table.heading('#0',text='Group'); self.table.column('#0',width=170,stretch=False)
        for key,title,w in zip(cols,['PID','Process','CPU %','RAM MB','Score / 100','Priority','Protection'],[65,220,85,90,100,85,190]):
            self.table.heading(key,text=title); self.table.column(key,width=w,anchor='w',stretch=key in ('name','protection'))
        self.table.pack(side='left',fill='both',expand=True); scroll=ttk.Scrollbar(frame,command=self.table.yview); scroll.pack(side='right',fill='y'); self.table.configure(yscrollcommand=scroll.set)
        tools=ttk.Frame(live); tools.pack(fill='x',pady=10)
        ttk.Label(tools,text='Review threshold').pack(side='left'); ttk.Spinbox(tools,from_=40,to=100,textvariable=self.threshold,width=5,state='readonly',command=self.render).pack(side='left',padx=6)
        ttk.Button(tools,text='Review candidates',command=self.review).pack(side='left',padx=6); ttk.Button(tools,text='End Process',command=self.end).pack(side='right'); ttk.Button(tools,text='End Task',command=self.end_task,style='Accent.TButton').pack(side='right',padx=8)
        self.detail=ttk.Label(live,text='Select a process to inspect. High score does not establish waste.',wraplength=900); self.detail.pack(anchor='w')
        self.table.bind('<<TreeviewSelect>>',self.inspect); self.search.trace_add('write',lambda *_:self.render()); self.risk.trace_add('write',lambda *_:self.render()); self.view.trace_add('write',lambda *_:self.render())
        ttk.Label(hist,text='System utilization • last 120 logged samples',font=('Segoe UI',16,'bold')).pack(anchor='w'); self.chart=tk.Canvas(hist,highlightthickness=0,height=270); self.chart.pack(fill='both',expand=True,pady=12); self.chart.bind('<Configure>',lambda _:self.draw())
        self.logbox=tk.Listbox(hist,height=5); self.logbox.pack(fill='x'); ttk.Button(hist,text='Export history',command=self.export_history).pack(anchor='e',pady=8)
        for title,body in [('Resource pressure score','S = 100 × (0.45C + 0.35M + 0.20P). C = mean machine CPU / 20%; M = RSS / 10% of physical RAM; both capped at 1. P = fraction of recent CPU samples at or above 5%. Uses up to five samples, minimum three.'),('Interpretation','This is a heuristic review priority, not proof of wasted resources. Weights and reference points are design assumptions. High ≥ 70; medium ≥ 40; low < 40. CPU is normalized across logical cores.'),('Safety','No automatic termination. Review each candidate and confirm manually. System processes, other accounts, application ancestors and changed process identities are blocked. Protection is not exhaustive. Ending a process may lose unsaved work, especially on Windows.'),('History','Actual machine CPU and RAM utilization logged every 15 seconds while monitoring. SQLite retains the most recent 10,000 records. No background service is installed.')]:
            ttk.Label(about,text=title,font=('Segoe UI',15,'bold')).pack(anchor='w',pady=(12,4)); ttk.Label(about,text=body,wraplength=760,justify='left').pack(anchor='w')
        self.status=ttk.Label(root,text='Starting monitor…',padding=(22,4)); self.status.pack(fill='x'); self.theme()
        self.db_ok=False
        self.results=queue.Queue(maxsize=1); self.stop=threading.Event(); self.enabled=threading.Event(); self.enabled.set(); self.worker_threshold=70; self.history_cache=[]; self.busy=False; self.ended=set(); self.group_rows={}; self.render_mode=None
        self.paused.trace_add("write", self.pause_changed); self.threshold.trace_add("write", self.threshold_changed)
        root.protocol("WM_DELETE_WINDOW", self.close); threading.Thread(target=self.monitor,daemon=True).start(); self.tick()
    def theme(self):
        dark=self.dark.get(); bg='#0b1220' if dark else '#eef3f9'; panel='#142238' if dark else '#ffffff'; fg='#e8eef6' if dark else '#172337'; accent='#24466b' if dark else '#c9def5'; self.bg,self.fg,self.panel=bg,fg,panel
        self.root.configure(bg=bg); s=self.style
        s.configure('.',background=bg,foreground=fg,fieldbackground=panel,font=('Segoe UI',10)); s.configure('Card.TFrame',background=panel); s.configure('Card.TLabel',background=panel,foreground=fg); s.configure('Treeview',background=panel,fieldbackground=panel,foreground=fg,rowheight=27); s.configure('Treeview.Heading',background=accent,foreground=fg); s.map('Treeview',background=[('selected',accent)],foreground=[('selected',fg)]); s.configure('TButton',padding=7,background=accent); s.configure('TNotebook',background=bg,borderwidth=0); s.configure('TNotebook.Tab',padding=(14,8),background=panel,foreground=fg); s.map('TNotebook.Tab',background=[('selected',accent),('active',accent)],foreground=[('selected',fg),('active',fg)]); s.configure('TCombobox',fieldbackground=panel,background=accent,foreground=fg,arrowcolor=fg); s.map('TCombobox',fieldbackground=[('readonly',panel)],foreground=[('readonly',fg)]); s.configure('TSpinbox',fieldbackground=panel,foreground=fg,arrowcolor=fg); s.map('TSpinbox',fieldbackground=[('readonly',panel)],foreground=[('readonly',fg)]); s.configure('Vertical.TScrollbar',background=accent,troughcolor=bg,arrowcolor=fg); s.configure('Accent.TButton',background='#087f83',foreground='white',padding=(15,9)); s.map('Accent.TButton',background=[('active','#096a70')]); s.configure('Treeview',rowheight=32,borderwidth=0); s.configure('Treeview.Heading',padding=7,font=('Segoe UI',10,'bold')); self.table.tag_configure('group',foreground='#66d9da' if dark else '#006d73',font=('Segoe UI',10,'bold')); self.chart.configure(bg=panel); self.logbox.configure(bg=panel,fg=fg); self.draw()
    def pause_changed(self,*_):
        if self.paused.get(): self.enabled.clear()
        else: self.enabled.set()
    def threshold_changed(self,*_):
        self.worker_threshold=self.threshold.get()
    def close(self):
        self.stop.set(); self.root.destroy()
    def publish(self,value):
        try: self.results.get_nowait()
        except queue.Empty: pass
        self.results.put_nowait(value)
    def monitor(self):
        try: database.init_db(); self.db_ok=True
        except Exception: self.db_ok=False
        while not self.stop.is_set():
            if not self.enabled.wait(.2): continue
            try:
                raw,metrics=self.collector.sample()
                rows=[classify(r,metrics['total_mb']) for r in raw]
                rows=[r for r in rows if r['protected'] not in ('Process exited','Process identity changed') and r['status'] != 'zombie']
                history=None; error=''
                if self.db_ok and time.monotonic()-self.last_log>=15:
                    try:
                        database.log(metrics,rows,self.worker_threshold); history=database.history(); self.last_log=time.monotonic()
                    except Exception as e: error=' • history unavailable: '+str(e)
                self.publish((rows,metrics,history,error))
            except Exception as e: self.publish((None,None,None,str(e)))
            self.stop.wait(2)
    def tick(self):
        try:
            if self.paused.get(): self.status.configure(text='Monitoring paused')
            else:
                try: rows,metrics,history,error=self.results.get_nowait()
                except queue.Empty: return
                if rows is None: self.status.configure(text='Monitoring error: '+error); return
                keys={(r['pid'],r['created']) for r in rows}
                self.ended.intersection_update(keys)
                self.rows,self.metrics=[r for r in rows if (r['pid'],r['created']) not in self.ended],metrics; self.render()
                if history is not None: self.history_cache=history; self.draw()
                self.status.configure(text='Live • background monitoring • '+time.strftime('%H:%M:%S')+error+('' if self.db_ok else ' • history unavailable'))
        finally: self.root.after(150,self.tick)
    def candidates(self): return [r for r in self.rows if r['score'] is not None and r['score']>=self.threshold.get() and not r['protected']]
    def filtered(self):
        q=self.search.get().lower(); f=self.risk.get(); return sorted([r for r in self.rows if (q in r['name'].lower() or q in str(r['pid'])) and (f=='All' or f==r['level'] or (f=='Protected' and r['protected']))],key=lambda r:r['score'] if r['score'] is not None else -1,reverse=True)
    def render(self):
        if not self.metrics: return
        for v,x in zip(self.values,[f"{self.metrics['cpu']:.1f}%",f"{self.metrics['ram']:.1f}%",str(len(self.rows)),str(len(self.candidates()))]): v.configure(text=x)
        mode=self.view.get()
        if mode!=self.render_mode:
            
            if self.table.get_children(): self.table.delete(*self.table.get_children())
            self.render_mode=mode
        filtered=self.filtered()
        if mode=='Protected': filtered=[r for r in filtered if r['protected']]
        grouped=groups(filtered) if mode=='Applications' else {}
        self.group_rows={}; desired=set(); order=[]
        def put(key,parent,vals,text='',tags=()):
            desired.add(key)
            if self.table.exists(key):
                self.table.item(key,values=vals,text=text,tags=tags)
                if self.table.parent(key)!=parent: self.table.move(key,parent,'end')
            else: self.table.insert(parent,'end',iid=key,values=vals,text=text,tags=tags)
        def put_row(r,parent=''):
            key=f"{r['pid']}:{r['created']}"
            vals=(r['pid'],r['name'],'—' if r['cpu'] is None else f"{r['cpu']:.1f}",f"{r['ram_mb']:.1f}",'—' if r['score'] is None else r['score'],r['level'],r['protected'] or 'Manual review')
            put(key,parent,vals)
        if mode=='Applications':
            for g,members in grouped.items():
                if g[0]=='pid': put_row(members[0]); continue
                key='group:'+repr(g); self.group_rows[key]=g
                scores=[r['score'] for r in members if r['score'] is not None]
                put(key,'',('—',members[0]['name'],f"{sum(r['cpu'] or 0 for r in members):.1f}",f"{sum(r['ram_mb'] for r in members):.1f}",max(scores) if scores else '—','Group','Review members'),f"{members[0]['name']} ({len(members)})",('group',))
                for r in members: put_row(r,key)
        else:
            for r in filtered: put_row(r)
        for key in self.table.get_children():
            if key not in desired: self.table.delete(key)
            else:
                for child in self.table.get_children(key):
                    if child not in desired: self.table.delete(child)
        self.inspect()
    def selected(self):
        s=self.table.selection(); return next((r for r in self.rows if s and f"{r['pid']}:{r['created']}"==s[0]),None)
    def end_task(self):
        if self.busy: return
        selection=self.table.selection(); r=self.selected()
        key=self.group_rows.get(selection[0]) if selection else None
        if key is None and r: key=group_key(r)
        if not key or key[0]!='exe': return messagebox.showwarning('Select application','Select an unprotected application with a verified executable path.')
        rows=groups(self.rows).get(key,[])
        if not rows: return
        if not messagebox.askyesno('Close application',f"Request close for {rows[0]['name']} ({len(rows)} detected processes)? Save your work first. Remaining processes will require separate confirmation."): return
        self.busy=True; result=queue.Queue()
        def work():
            try: result.put(end_group(rows))
            except Exception as e: result.put(([],[str(e)],[]))
        def poll():
            try: ended,failed,remaining=result.get_nowait()
            except queue.Empty: self.root.after(100,poll); return
            self.ended.update(ended); self.rows=[x for x in self.rows if (x['pid'],x['created']) not in self.ended]; self.render()
            if remaining and messagebox.askyesno('Processes still running',f"{len(remaining)} confirmed processes remain. Force termination may lose unsaved work. End these processes now?"):
                def force():
                    done=[]; errors=list(failed)
                    for x in remaining:
                        ok,msg=terminate(x['pid'],x['created'])
                        if ok or msg=='Process exited': done.append((x['pid'],x['created']))
                        else: errors.append(f"PID {x['pid']}: {msg}")
                    result.put((done,errors,[]))
                threading.Thread(target=force,daemon=True).start(); self.root.after(100,poll); return
            self.busy=False
            messagebox.showinfo('Close result',f"Verified exited in this step: {len(ended)}. Remaining: {len(remaining)}. Errors: {len(failed)}. Newly launched or different executable processes may remain.\n"+'\n'.join(failed[:8]))
        threading.Thread(target=work,daemon=True).start(); poll()
    def inspect(self,*_):
        r=self.selected()
        if r: self.detail.configure(text=f"{r['name']} | Mean CPU {r['mean_cpu']:.2f}% | Sustained CPU samples {r['persistence']:.0%} | {r['status']} | {r['protected'] or 'Check purpose and save work before ending.'}")
        else: self.detail.configure(text='Select a group for End Task, or expand it and select a PID for End Process. Group score is maximum member score; RAM is summed RSS.')
    def review(self):
        rows=self.candidates(); messagebox.showinfo('Review candidates','\n'.join(f"{r['name']} (PID {r['pid']}): {r['score']}" for r in sorted(rows,key=lambda r:r['score'],reverse=True)[:25]) or 'No candidates. Scores require at least three samples.');
    def end(self):
        r=self.selected()
        if not r: return messagebox.showinfo('Select process','Select a process first.')
        if r['protected']: return messagebox.showwarning('Protected',r['protected'])
        if messagebox.askyesno('Confirm termination',f"End {r['name']} (PID {r['pid']})? Unsaved work may be lost. A high score alone is not a reason to end a process."):
            if self.busy: return
            self.busy=True
            result=queue.Queue()
            def work():
                try: result.put(terminate(r['pid'],r['created']))
                except Exception as e: result.put((False,str(e)))
            def poll():
                try: ok,msg=result.get_nowait()
                except queue.Empty: self.root.after(100,poll); return
                self.busy=False
                if ok:
                    key=(r['pid'],r['created'])
                    self.ended.add(key)
                    self.rows=[x for x in self.rows if (x['pid'],x['created']) != key]
                    self.render()
                self.logbox.insert(0,time.strftime('%H:%M:%S')+' '+r['name']+': '+msg)
                messagebox.showinfo('Result',msg) if ok else messagebox.showwarning('Result',msg)
            threading.Thread(target=work,daemon=True).start(); poll()
    def draw(self):
        self.chart.delete('all'); w=max(self.chart.winfo_width(),200); h=max(self.chart.winfo_height(),150); x0,y0=45,h-35; x1,y1=w-20,30
        for v in range(0,101,25):
            y=y0-(y0-y1)*v/100; self.chart.create_line(x0,y,x1,y,fill='#64748b',dash=(2,5)); self.chart.create_text(x0-18,y,text=str(v),fill=self.fg)
        data=getattr(self,'history_cache',[])
        for idx,color,label in [(1,'#38bdf8','CPU %'),(2,'#f59e0b','RAM %')]:
            pts=[(x0+(x1-x0)*i/max(len(data)-1,1),y0-(y0-y1)*r[idx]/100) for i,r in enumerate(data)]
            if len(pts)>1:self.chart.create_line(*[v for p in pts for v in p],fill=color,width=2)
            elif pts:self.chart.create_oval(pts[0][0]-3,pts[0][1]-3,pts[0][0]+3,pts[0][1]+3,fill=color)
            self.chart.create_text(100+(idx-1)*110,12,text=label,fill=color)
        if not data:self.chart.create_text(w/2,h/2,text='Waiting for history samples',fill=self.fg)
    def save(self,headers,rows):
        p=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
        if p:
            try:
                with open(p,'w',newline='',encoding='utf-8-sig') as f: writer=csv.writer(f); writer.writerow(headers); writer.writerows(rows)
            except OSError as e: messagebox.showerror('Export failed',str(e))
    def export(self): self.save(['PID','Name','CPU %','RAM MB','Pressure score','Priority','Protection'],[[r[k] for k in ('pid','name','cpu','ram_mb','score','level','protected')] for r in self.filtered()])
    def export_history(self):
        try: self.save(['Timestamp','CPU %','RAM %','Processes','Candidates'],database.history(10000))
        except Exception as e: messagebox.showerror('History',str(e))

if __name__=='__main__':
    root=tk.Tk(); App(root); root.mainloop()
