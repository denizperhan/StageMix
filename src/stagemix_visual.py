from __future__ import annotations
import math, re, cmath
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from stagemix import SceneDocument as BaseSceneDocument
from blank_session import BlankSession
from blank_scene import BlankSceneDocument

APP_VERSION = "0.5.0"
RATIOS = (1.1, 1.3, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 7.0, 10.0, 20.0, 100.0)
MODES = ("LCut", "LShv", "PEQ", "VEQ", "HShv", "HCut")
GEQ_FREQUENCIES = ("20", "25", "31.5", "40", "50", "63", "80", "100", "125", "160", "200", "250", "315", "400", "500", "630", "800", "1k", "1k25", "1k6", "2k", "2k5", "3k15", "4k", "5k", "6k3", "8k", "10k", "12k5", "16k", "20k")


def parse_freq(value):
    value = value.lower().strip()
    if "k" in value:
        a, b = value.split("k", 1)
        if not b.isdigit():
            raise ValueError("Geçersiz X32 frekans alanı: " + value)
        return float(a) * 1000 + int(b) / (10 ** len(b)) * 1000
    return float(value)


def format_freq(hz):
    hz = max(20.0, min(20000.0, float(hz)))
    if hz < 1000:
        return f"{hz:.1f}"
    whole = int(hz // 1000)
    frac = int(round((hz - whole * 1000) / 10))
    if frac >= 100:
        whole, frac = whole + 1, 0
    return f"{whole}k{frac:02d}"


class SceneDocument(BaseSceneDocument):
    """Adds verified EQ and channel dynamics editing to the lossless SCN reader."""
    def _replace_tokens(self, address, replacements):
        indexes = self._index.get(address, [])
        if not indexes:
            raise ValueError(address + " satırı bulunamadı; tahmini satır eklenmedi.")
        line_index = indexes[0]
        line = self.lines[line_index]
        matches = list(re.finditer(r'"(?:\\.|[^"\\])*"|[^\s]+', line))
        if any(i >= len(matches) for i in replacements):
            raise ValueError(address + " satırının alan sayısı yetersiz.")
        for i, value in sorted(replacements.items(), reverse=True):
            m = matches[i]
            line = line[:m.start()] + str(value) + line[m.end():]
        self.lines[line_index] = line
        BaseSceneDocument.__init__(self, "".join(self.lines).encode("utf-8"), self.path)

    def eq_enabled(self, channel):
        line = self.raw(f"/ch/{channel:02d}/eq")
        if not line:
            raise ValueError("EQ enable satırı bulunamadı.")
        return self.tokens(line)[1].upper() == "ON"

    def set_eq_enabled(self, channel, enabled):
        self._replace_tokens(f"/ch/{channel:02d}/eq", {1: "ON" if enabled else "OFF"})

    def eq_band(self, channel, band):
        address = f"/ch/{channel:02d}/eq/{band}"
        line = self.raw(address)
        if not line:
            raise ValueError(address + " bulunamadı.")
        t = self.tokens(line)
        if len(t) < 5:
            raise ValueError(address + " biçimi tanınmadı.")
        return {"band": band, "mode": t[1], "frequency": parse_freq(t[2]),
                "gain": float(t[3]), "q": float(t[4])}

    def set_eq_band(self, channel, band, mode, frequency, gain, q):
        if mode not in MODES:
            raise ValueError("Desteklenmeyen EQ filtresi.")
        if not 20 <= frequency <= 20000 or not -15 <= gain <= 15 or not 0.3 <= q <= 10:
            raise ValueError("EQ aralığı dışında değer.")
        self._replace_tokens(f"/ch/{channel:02d}/eq/{band}",
            {1: mode, 2: format_freq(frequency), 3: f"{gain:+.2f}", 4: f"{q:.1f}"})

    def preamp(self, channel):
        line = self.raw(f"/ch/{channel:02d}/preamp")
        if not line:
            raise ValueError("Preamp satırı bulunamadı.")
        t = self.tokens(line)
        if len(t) < 6:
            raise ValueError("Preamp satırı tanınmadı.")
        return {"hpf": t[3].upper() == "ON", "slope": t[4], "frequency": float(t[5])}

    def set_hpf(self, channel, enabled, frequency):
        if not 20 <= frequency <= 400:
            raise ValueError("Input low cut 20–400 Hz olmalı.")
        self._replace_tokens(f"/ch/{channel:02d}/preamp",
            {3: "ON" if enabled else "OFF", 5: f"{frequency:.0f}"})

    def dynamics(self, channel):
        line = self.raw(f"/ch/{channel:02d}/dyn")
        if not line:
            raise ValueError("Dynamics satırı bulunamadı.")
        t = self.tokens(line)
        if len(t) < 13:
            raise ValueError("Dynamics satırı tanınmadı.")
        return {"enabled": t[1].upper() == "ON", "mode": t[2].upper(),
                "detector": t[3].upper(), "envelope": t[4].upper(),
                "threshold": float(t[5]), "ratio": float(t[6]), "knee": float(t[7]),
                "makeup": float(t[8]), "attack": float(t[9]), "hold": float(t[10]),
                "release": float(t[11]), "position": t[12].upper()}

    def set_main_geq_band(self, band, gain_db):
        if not 1 <= band <= 31:
            raise ValueError("GEQ band must be between 1 and 31")
        gain = float(gain_db)
        if not -15.0 <= gain <= 15.0:
            raise ValueError("GEQ gain must be between -15 and +15 dB")
        self._replace_tokens("/fx/5/par", {band: f"{gain:+.1f}"})

    def reset_main_geq(self):
        self._replace_tokens("/fx/5/par", {index: "0.0" for index in range(1, 33)})

    def set_dynamics(self, channel, v):
        ratio = min(RATIOS, key=lambda x: abs(x - float(v["ratio"])))
        self._replace_tokens(f"/ch/{channel:02d}/dyn", {
            1: "ON" if v["enabled"] else "OFF",
            2: "COMP" if v["mode"] == "COMP" else "EXP",
            3: "PEAK" if v["detector"] == "PEAK" else "RMS",
            4: "LOG" if v["envelope"] == "LOG" else "LIN",
            5: f"{max(-60,min(0,float(v['threshold']))):.1f}",
            6: f"{ratio:.1f}",
            7: f"{max(0,min(5,float(v['knee']))):.0f}",
            8: f"{max(0,min(24,float(v['makeup']))):.2f}",
            9: f"{max(0,min(120,float(v['attack']))):.1f}",
            10: f"{max(.02,min(2000,float(v['hold']))):.1f}",
            11: f"{max(5,min(4000,float(v['release']))):.1f}",
        })


def _response(mode, f0, gain, q, f):
    mode = mode.upper()
    f0 = max(10.0, min(23000.0, f0))
    if mode == "LCUT":
        return 20 * math.log10(max(1 / math.sqrt(1 + (f0 / max(f, 1)) ** 4), 1e-8))
    if mode == "HCUT":
        return 20 * math.log10(max(1 / math.sqrt(1 + (max(f, 1) / f0) ** 4), 1e-8))
    fs = 48000.0
    w = 2 * math.pi * f0 / fs
    c, sn = math.cos(w), math.sin(w)
    A = 10 ** (gain / 40)
    q = max(.3, min(10, q))
    if mode in ("PEQ", "VEQ"):
        a = sn / (2 * q)
        coeff = (1+a*A, -2*c, 1-a*A, 1+a/A, -2*c, 1-a/A)
    elif mode in ("LSHV", "HSHV"):
        alpha = sn/2 * math.sqrt(max(0, (A+1/A)*0+2))
        beta = 2*math.sqrt(A)*alpha
        if mode == "LSHV":
            coeff = (A*((A+1)-(A-1)*c+beta), 2*A*((A-1)-(A+1)*c),
                     A*((A+1)-(A-1)*c-beta), (A+1)+(A-1)*c+beta,
                     -2*((A-1)+(A+1)*c), (A+1)+(A-1)*c-beta)
        else:
            coeff = (A*((A+1)+(A-1)*c+beta), -2*A*((A-1)+(A+1)*c),
                     A*((A+1)+(A-1)*c-beta), (A+1)-(A-1)*c+beta,
                     2*((A-1)-(A+1)*c), (A+1)-(A-1)*c-beta)
    else:
        return 0.0
    b0,b1,b2,a0,a1,a2 = coeff
    z = cmath.exp(-1j * 2 * math.pi * f / fs)
    h = (b0+b1*z+b2*z*z)/(a0+a1*z+a2*z*z)
    return 20 * math.log10(max(abs(h), 1e-8))


def compressor_output(inp, threshold, ratio, knee):
    ratio, knee = max(1.0, ratio), max(0.0, knee)
    if knee < .001:
        return inp if inp <= threshold else threshold + (inp-threshold)/ratio
    lo, hi = threshold-knee/2, threshold+knee/2
    if inp < lo:
        return inp
    if inp > hi:
        return threshold + (inp-threshold)/ratio
    return inp + (1/ratio-1)*(inp-lo)**2/(2*knee)


class EQGraph(tk.Canvas):
    colors = ("#4fc3f7", "#ffca58", "#c792ea", "#68d391")
    def __init__(self, master, app, **kw):
        super().__init__(master, bg="#101820", highlightthickness=1,
                         highlightbackground="#344654", **kw)
        self.app, self.bands, self.active = app, [], 1
        self.hpf, self.hpf_hz = False, 80
        self.bind("<Configure>", lambda e:self.draw())
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.drag)

    def geometry(self):
        w,h=max(500,self.winfo_width()),max(220,self.winfo_height())
        return w,h,50,w-22,18,h-34

    def fx(self, hz):
        w,h,l,r,t,b=self.geometry()
        return l+math.log(max(20,min(20000,hz))/20,1000)*(r-l)

    def xf(self, x):
        w,h,l,r,t,b=self.geometry()
        return 20*1000**max(0,min(1,(x-l)/(r-l)))

    def gy(self, db):
        w,h,l,r,t,b=self.geometry()
        return t+(18-max(-18,min(18,db)))/36*(b-t)

    def yg(self, y):
        w,h,l,r,t,b=self.geometry()
        return max(-15,min(15,18-(y-t)/max(1,b-t)*36))

    def set_data(self,bands,active,hpf,hpf_hz):
        self.bands,self.active,self.hpf,self.hpf_hz=bands,active,hpf,hpf_hz
        self.draw()

    def total(self,f):
        val=sum(_response(b["mode"],b["frequency"],b["gain"],b["q"],f) for b in self.bands)
        if self.hpf:
            val += 20*math.log10(max(1/math.sqrt(1+(self.hpf_hz/max(f,1))**8),1e-8))
        return val

    def draw(self):
        self.delete("all")
        w,h,l,r,t,b=self.geometry()
        for db in (-18,-12,-6,0,6,12,18):
            y=self.gy(db)
            self.create_line(l,y,r,y,fill="#293945" if db else "#607682",
                             dash=(2,3) if db else ())
            self.create_text(l-8,y,text=str(db),fill="#94a7b2",anchor="e",
                             font=("Segoe UI",8))
        ticks=(20,50,100,200,500,1000,2000,5000,10000,20000)
        for hz in ticks:
            x=self.fx(hz); self.create_line(x,t,x,b,fill="#22313b",dash=(2,4))
            self.create_text(x,b+13,text=f"{hz//1000}k" if hz>=1000 else str(hz),
                             fill="#94a7b2",anchor="n",font=("Segoe UI",8))
        self.create_text(l,6,text="EQ RESPONSE · dB",fill="#b6c6cf",
                         anchor="nw",font=("Segoe UI Semibold",9))
        pts=[]
        for i in range(301):
            f=20*1000**(i/300)
            pts.extend((l+(r-l)*i/300,self.gy(self.total(f))))
        if pts:
            self.create_line(*pts,fill="#7ee0c3",width=2.5)
        for i,band in enumerate(self.bands):
            x=self.fx(band["frequency"])
            y=self.gy(0 if band["mode"] in ("LCut","HCut") else band["gain"])
            rr=8 if i+1==self.active else 6
            color=self.colors[i%4]
            self.create_oval(x-rr,y-rr,x+rr,y+rr,fill=color,outline="#f1f5f9",width=2)
            self.create_text(x,y-14,text=str(i+1),fill=color,font=("Segoe UI Semibold",9))

    def press(self,e):
        choices=[]
        for i,b in enumerate(self.bands):
            x=self.fx(b["frequency"]); y=self.gy(0 if b["mode"] in ("LCut","HCut") else b["gain"])
            choices.append((math.hypot(x-e.x,y-e.y),i+1))
        if choices and min(choices)[0]<28:
            self.app.select_band(min(choices)[1])
            self.drag(e)

    def drag(self,e):
        band=self.bands[self.active-1]
        gain=band["gain"] if band["mode"] in ("LCut","HCut") else self.yg(e.y)
        self.app.change_eq(frequency=self.xf(e.x),gain=gain)


class DynamicsGraph(tk.Canvas):
    def __init__(self,master,**kw):
        super().__init__(master,bg="#101820",highlightthickness=1,
                         highlightbackground="#344654",**kw)
        self.threshold,self.ratio,self.knee=-14,4,1
        self.bind("<Configure>",lambda e:self.draw())

    def set_data(self,t,r,k):
        self.threshold,self.ratio,self.knee=t,r,k
        self.draw()

    def xy(self,db):
        w,h=max(420,self.winfo_width()),max(240,self.winfo_height())
        l,r,t,b=48,w-18,18,h-38
        return l+(db+60)/60*(r-l),b-(db+60)/60*(b-t)

    def draw(self):
        self.delete("all")
        w,h=max(420,self.winfo_width()),max(240,self.winfo_height())
        l,r,t,b=48,w-18,18,h-38
        for db in range(-60,1,10):
            x,y=self.xy(db)
            self.create_line(l,y,r,y,fill="#293945",dash=(2,3))
            self.create_line(x,t,x,b,fill="#22313b",dash=(2,3))
            self.create_text(l-8,y,text=str(db),fill="#94a7b2",anchor="e",font=("Segoe UI",8))
            self.create_text(x,b+13,text=str(db),fill="#94a7b2",anchor="n",font=("Segoe UI",8))
        self.create_text(l,6,text="OUTPUT dB",fill="#b6c6cf",anchor="nw",font=("Segoe UI Semibold",9))
        self.create_text((l+r)/2,h-5,text="INPUT dB",fill="#94a7b2",anchor="s",font=("Segoe UI",8))
        self.create_line(*self.xy(-60),*self.xy(0),fill="#536a77",dash=(5,4))
        pts=[]
        for i in range(241):
            inp=-60+i*.25
            pts.extend(self.xy(compressor_output(inp,self.threshold,self.ratio,self.knee)))
        self.create_line(*pts,fill="#ffbd69",width=3)
        x,y=self.xy(self.threshold)
        self.create_line(x,t,x,b,fill="#df9260",dash=(4,3))
        self.create_text(x+5,t+7,text=f"THR {self.threshold:.1f} dB",
                         fill="#ffc58e",anchor="nw",font=("Segoe UI",8))
        self.create_text(r-4,t+5,text=f"RATIO {self.ratio:g}:1",
                         fill="#ffc58e",anchor="ne",font=("Segoe UI Semibold",9))


class StageMixApp(tk.Tk):
    BG="#171d24"; PANEL="#222c35"; CARD="#293640"; FG="#edf3f6"; MUTED="#a3b2bc"
    def __init__(self):
        super().__init__()
        self.title(f"StageMix Offline Editor {APP_VERSION}")
        self.geometry("1480x930"); self.minsize(1120,760); self.configure(bg=self.BG)
        self.doc=SceneDocument(BlankSceneDocument.create().data); self.is_blank=True; self.selected=1; self.building=False; self.blank=BlankSession(); self.section_key='inputs'
        self.style(); self.shell()
        self.status.configure(text="Boş oturum hazır · 32 input, 16 bus, 6 matrix ve Main L/R. SCN içe aktarma isteğe bağlı.")

    def style(self):
        s=ttk.Style(self); s.theme_use("clam")
        s.configure(".",background=self.PANEL,foreground=self.FG,fieldbackground="#111820",bordercolor="#3b4b56")
        s.configure("TFrame",background=self.BG); s.configure("Panel.TFrame",background=self.PANEL)
        s.configure("TLabel",background=self.BG,foreground=self.FG,font=("Segoe UI",10))
        s.configure("Panel.TLabel",background=self.PANEL,foreground=self.FG)
        s.configure("Muted.TLabel",background=self.PANEL,foreground=self.MUTED)
        s.configure("Heading.TLabel",background=self.PANEL,foreground="white",font=("Segoe UI Semibold",12))
        s.configure("TButton",padding=(10,7),background="#3b4e5b",foreground="white")
        s.map("TButton",background=[("active","#4d6878")])
        s.configure("TCheckbutton",background=self.PANEL,foreground=self.FG)
        s.configure("TCombobox",fieldbackground="#111820",background="#344650",foreground=self.FG)
        s.configure("TNotebook",background=self.PANEL,borderwidth=0)
        s.configure("TNotebook.Tab",background="#303e48",foreground=self.FG,padding=(18,9))
        s.map("TNotebook.Tab",background=[("selected","#177f79")],foreground=[("selected","white")])
        s.configure("Treeview",background=self.PANEL,fieldbackground=self.PANEL,foreground=self.FG,rowheight=30)
        s.map("Treeview",background=[("selected","#176e70")])
        s.configure("Treeview.Heading",background="#34434d",foreground="white")

    def shell(self):
        top=tk.Frame(self,bg="#111820",padx=16,pady=12); top.pack(fill="x")
        tk.Label(top,text="STAGEMIX",bg="#111820",fg="white",font=("Segoe UI Semibold",19)).pack(side="left")
        tk.Label(top,text="  OFFLINE SHOW EDITOR / X32",bg="#111820",fg="#8fa3af",
                 font=("Segoe UI",9)).pack(side="left",pady=(7,0))
        for label,cmd,color in [("SCN AÇ",self.open_file,"#344650"),("FARKLI KAYDET",self.save_as,"#177f79"),("USB AKTAR",self.export_usb,"#344650")]:
            tk.Button(top,text=label,command=cmd,relief="flat",bd=0,bg=color,fg="white",
                      padx=13,pady=8,font=("Segoe UI Semibold",9),cursor="hand2").pack(side="right",padx=4)
        self.status=tk.Label(self,text="",anchor="w",bg="#263b43",fg="#c9e9e4",padx=15,pady=7)
        self.status.pack(fill="x")
        pane=ttk.Panedwindow(self,orient="horizontal"); pane.pack(fill="both",expand=True,padx=12,pady=12)
        left=ttk.Frame(pane,style="Panel.TFrame",padding=10); self.work=ttk.Frame(pane,style="Panel.TFrame",padding=12)
        pane.add(left,weight=1); pane.add(self.work,weight=4)
        ttk.Label(left,text="MİKSER BÖLÜMÜ",style="Heading.TLabel").pack(anchor="w",pady=(2,6))
        self.section_var=tk.StringVar(value="Input Channels")
        self.section_box=ttk.Combobox(left,textvariable=self.section_var,state="readonly",values=("Input Channels","Mix Buses","Matrices","Main L/R"))
        self.section_box.pack(fill="x",pady=(0,10)); self.section_box.bind("<<ComboboxSelected>>",self.change_section)
        ttk.Label(left,text="KANALLAR",style="Muted.TLabel").pack(anchor="w",pady=(2,6))
        self.tree=ttk.Treeview(left,columns=("name","eq","dyn"),show="headings",selectmode="browse")
        for col,label,width in (("name","CHANNEL",155),("eq","EQ",42),("dyn","DYN",42)):
            self.tree.heading(col,text=label); self.tree.column(col,width=width,anchor="w" if col=="name" else "center",stretch=col=="name")
        self.tree.pack(fill="both",expand=True); self.tree.bind("<<TreeviewSelect>>",self.on_select)
        ttk.Label(left,text="32 INPUTS · 16 BUSES · 6 MATRIX · MAIN L/R",style="Muted.TLabel").pack(anchor="w",pady=(10,0))
        self.populate_blank_tree()
        self.tree.selection_set("1")
        self.render(1)

    def populate_blank_tree(self):
        self.tree.delete(*self.tree.get_children())
        counts={"inputs":32,"buses":16,"matrices":6,"main_lr":1}
        labels={"inputs":"CH","buses":"BUS","matrices":"MTX","main_lr":"MAIN L/R"}
        for n in range(1,counts[self.section_key]+1):
            name=labels[self.section_key] if self.section_key=="main_lr" else f"{labels[self.section_key]} {n:02d}"
            self.tree.insert("","end",iid=str(n),values=(name,"0 dB","OFF"))

    def change_section(self,_event=None):
        self.section_key={"Input Channels":"inputs","Mix Buses":"buses","Matrices":"matrices","Main L/R":"main_lr"}[self.section_var.get()]
        self.populate_blank_tree()
        self.tree.selection_set("1")
        if self.section_key=="inputs": self.render(1)
        else: self.render_blank(1)

    def render_blank(self,n):
        self.selected=n
        for w in self.work.winfo_children(): w.destroy()
        labels={"inputs":f"INPUT CHANNEL {n:02d}","buses":f"MIX BUS {n:02d}","matrices":f"MATRIX {n:02d}","main_lr":"MAIN L/R"}
        tk.Label(self.work,text=labels[self.section_key],bg=self.PANEL,fg="white",font=("Segoe UI Semibold",19)).pack(anchor="w",pady=8)
        tk.Label(self.work,text=("BOŞ OTURUM · NÖTR BAŞLANGIÇ" if self.is_blank else "SCN AÇILDI · BU BÖLÜM GÖRSEL EDİTÖRDE HENÜZ DESTEKLENMİYOR"),bg=self.PANEL,fg="#81d7ca",font=("Segoe UI Semibold",11)).pack(anchor="w",pady=6)
        if not self.is_blank:
            ttk.Label(self.work,text="Açılan SCN dosyasındaki bus, matrix ve Main L/R parametre görünümü henüz desteklenmiyor. Bu dosyanın ilgili satırları değiştirilmeden korunur.",style="Muted.TLabel",wraplength=850).pack(anchor="w",pady=12)
            return
        if self.section_key=="main_lr":
            tk.Label(self.work,text="31-BAND GRAPHIC EQ · MAIN L/R",bg=self.PANEL,fg=self.FG,font=("Segoe UI Semibold",12)).pack(anchor="w",pady=8)
            grid=tk.Frame(self.work,bg=self.PANEL); grid.pack(anchor="w")
            for i,gain in enumerate(self.blank.geq_main_lr,1):
                cell=tk.Frame(grid,bg=self.CARD,padx=5,pady=5); cell.grid(row=(i-1)//8,column=(i-1)%8,padx=3,pady=3)
                tk.Label(cell,text=GEQ_FREQUENCIES[i-1],bg=self.CARD,fg=self.MUTED).pack()
                var=tk.StringVar(value=f"{gain:.1f}")
                spin=ttk.Spinbox(cell,textvariable=var,from_=-15,to=15,increment=.5,width=6)
                spin.pack()
                def apply(v=var,band=i):
                    try:
                        gain=float(v.get())
                        self.blank.set_main_geq_band(band,gain)
                        self.doc.set_main_geq_band(band,gain)
                        self.status.configure(text=f"Main L/R GEQ band {band}: {gain:+.1f} dB")
                    except ValueError as e: messagebox.showerror("GEQ değeri geçersiz",str(e))
                spin.bind("<Return>",lambda e,fn=apply:fn()); spin.bind("<FocusOut>",lambda e,fn=apply:fn())
            ttk.Button(self.work,text="GEQ'yu 0 dB'ye sıfırla",command=self.reset_blank_geq).pack(anchor="w",pady=10)
            ttk.Label(self.work,text="Matrix kanallarında insert GEQ bulunmaz.",style="Muted.TLabel").pack(anchor="w")
        else:
            bands=4 if self.section_key=="inputs" else 6
            tk.Label(self.work,text=f"{bands}-BAND PARAMETRIC EQ · GAIN 0.0 dB",bg=self.PANEL,fg=self.FG,font=("Segoe UI Semibold",12)).pack(anchor="w",pady=8)
            grid=tk.Frame(self.work,bg=self.PANEL); grid.pack(anchor="w")
            for i in range(1,bands+1):
                cell=tk.Frame(grid,bg=self.CARD,padx=12,pady=10); cell.grid(row=0,column=i-1,padx=4)
                tk.Label(cell,text=f"BAND {i}",bg=self.CARD,fg=self.MUTED).pack()
                tk.Label(cell,text="0.0 dB",bg=self.CARD,fg="#81d7ca",font=("Segoe UI Semibold",12)).pack(pady=4)
        ttk.Label(self.work,text="SCN, seçili kanal gruplarının nötr strip ayarlarını taşır; console routing, output patch, DCA ve diğer show ayarlarını sıfırlamaz.",style="Muted.TLabel",wraplength=850).pack(anchor="w",pady=12)

    def reset_blank_geq(self):
        self.blank.reset_main_geq()
        self.doc.reset_main_geq()
        self.render_blank(1)
        self.status.configure(text="Main L/R 31-band GEQ sıfırlandı.")

    def empty(self):
        for w in self.work.winfo_children(): w.destroy()
        ttk.Label(self.work,text="SHOW WORKSPACE",font=("Segoe UI Semibold",18),style="Heading.TLabel").pack(anchor="w",pady=8)
        ttk.Label(self.work,text="X32 Scene dosyanızı açın. Kanal seçtiğinizde görsel EQ ve compressor panelleri burada açılır.",style="Panel.TLabel").pack(anchor="w")

    def open_file(self):
        path=filedialog.askopenfilename(title="X32 Scene aç",filetypes=[("X32 Scene","*.scn"),("Tüm dosyalar","*.*")])
        if not path:return
        try:
            doc=SceneDocument(Path(path).read_bytes(),path); channels=doc.channels()
            if not channels: raise ValueError("X32 input kanalları bulunamadı.")
            self.doc=doc; self.is_blank=False; self.section_key="inputs"; self.section_var.set("Input Channels"); self.tree.delete(*self.tree.get_children())
            for c in channels:
                self.tree.insert("","end",iid=str(c["number"]),values=(
                    f'{c["number"]:02d}  {c["name"]}',
                    "ON" if doc.eq_enabled(c["number"]) else "OFF",
                    "ON" if doc.dynamics(c["number"])["enabled"] else "OFF"))
            self.tree.selection_set("1"); self.render(1)
            self.status.configure(text=f"{Path(path).name} · 32 kanal · {len(doc.lines):,} satır · Düzenlemeler bellekte; kaydetmeden önce yeni dosya oluşturun.")
        except Exception as e: messagebox.showerror("SCN açılamadı",str(e))

    def on_select(self,_=None):
        sel=self.tree.selection()
        if sel:
            self.selected=int(sel[0])
            if self.section_key=="inputs": self.render(self.selected)
            else: self.render_blank(self.selected)

    def render(self,n):
        if self.doc is None:
            self.render_blank(n)
            return
        self.selected=n; c=self.doc.channel(n)
        for w in self.work.winfo_children():w.destroy()
        head=tk.Frame(self.work,bg=self.PANEL); head.pack(fill="x",pady=(0,10))
        tk.Label(head,text=f"CH {n:02d}",bg=self.PANEL,fg="white",font=("Segoe UI Semibold",19)).pack(side="left")
        tk.Label(head,text=c["name"],bg=self.PANEL,fg="#81d7ca",font=("Segoe UI Semibold",14)).pack(side="left",padx=12,pady=(5,0))
        ttk.Button(head,text="Kanal adını düzenle",command=lambda:self.rename(n)).pack(side="right")
        self.tabs=ttk.Notebook(self.work); self.tabs.pack(fill="both",expand=True)
        self.eqpage=ttk.Frame(self.tabs,style="Panel.TFrame",padding=12)
        self.cmppage=ttk.Frame(self.tabs,style="Panel.TFrame",padding=12)
        self.rawpage=ttk.Frame(self.tabs,style="Panel.TFrame",padding=12)
        self.tabs.add(self.eqpage,text="  EQUALIZER  "); self.tabs.add(self.cmppage,text="  COMPRESSOR  "); self.tabs.add(self.rawpage,text="  PARAMETRELER  ")
        self.build_eq(n); self.build_comp(n); self.build_raw(n)

    def spin(self,parent,var,lo,hi,step,callback,width=13):
        w=ttk.Spinbox(parent,textvariable=var,from_=lo,to=hi,increment=step,width=width,command=callback)
        w.pack(fill="x",pady=(5,0)); w.bind("<Return>",lambda e:callback()); w.bind("<FocusOut>",lambda e:callback())
        return w

    def build_eq(self,n):
        self.building=True
        self.bands=[self.doc.eq_band(n,i) for i in range(1,5)]
        pre=self.doc.preamp(n)
        bar=tk.Frame(self.eqpage,bg=self.PANEL); bar.pack(fill="x",pady=(0,8))
        self.eq_on=tk.BooleanVar(value=self.doc.eq_enabled(n))
        ttk.Checkbutton(bar,text="EQ IN / OUT",variable=self.eq_on,command=self.eq_toggle).pack(side="left")
        tk.Label(bar,text="4-BAND INPUT CHANNEL EQ",bg=self.PANEL,fg=self.MUTED).pack(side="right")
        self.eqgraph=EQGraph(self.eqpage,self,height=285); self.eqgraph.pack(fill="x",pady=(0,12))
        row=tk.Frame(self.eqpage,bg=self.PANEL); row.pack(fill="x",pady=(0,8))
        for i,color in enumerate(EQGraph.colors,1):
            tk.Button(row,text=f"BAND {i}",command=lambda b=i:self.select_band(b),bg=color,fg="#101820",
                      relief="flat",bd=0,padx=13,pady=7,font=("Segoe UI Semibold",9)).pack(side="left",padx=(0,6))
        controls=tk.Frame(self.eqpage,bg=self.CARD,padx=12,pady=10); controls.pack(fill="x",pady=(0,10))
        self.mode=tk.StringVar(); self.freq=tk.StringVar(); self.gain=tk.StringVar(); self.q=tk.StringVar()
        for i,label in enumerate(("FILTER TYPE","FREQUENCY · Hz","GAIN · dB","Q / WIDTH")):
            tk.Label(controls,text=label,bg=self.CARD,fg=self.MUTED,font=("Segoe UI Semibold",8)).grid(row=0,column=i,sticky="w",padx=8)
        self.modebox=ttk.Combobox(controls,textvariable=self.mode,state="readonly",width=12)
        self.modebox.grid(row=1,column=0,sticky="ew",padx=8,pady=(5,0)); self.modebox.bind("<<ComboboxSelected>>",lambda e:self.eq_change())
        self.freqspin=self.spin_grid(controls,self.freq,20,20000,1,1,self.eq_change)
        self.gainspin=self.spin_grid(controls,self.gain,-15,15,.5,2,self.eq_change)
        self.qspin=self.spin_grid(controls,self.q,.3,10,.1,3,self.eq_change)
        for i in range(4):controls.columnconfigure(i,weight=1)
        hp=tk.Frame(self.eqpage,bg=self.CARD,padx=12,pady=9); hp.pack(fill="x")
        self.hpf_on=tk.BooleanVar(value=pre["hpf"]); self.hpf_hz=tk.StringVar(value=f'{pre["frequency"]:.0f}')
        ttk.Checkbutton(hp,text="INPUT LOW CUT (PREAMP HPF)",variable=self.hpf_on,command=self.hpf_change).pack(side="left")
        tk.Label(hp,text="FREQUENCY",bg=self.CARD,fg=self.MUTED).pack(side="left",padx=(20,6))
        sp=ttk.Spinbox(hp,textvariable=self.hpf_hz,from_=20,to=400,increment=1,width=9,command=self.hpf_change)
        sp.pack(side="left"); sp.bind("<Return>",lambda e:self.hpf_change()); sp.bind("<FocusOut>",lambda e:self.hpf_change())
        tk.Label(hp,text="24 dB/oct",bg=self.CARD,fg=self.MUTED).pack(side="left",padx=8)
        tk.Label(self.eqpage,text="Eğri parametrelerden hesaplanan önizlemedir; VEQ voicing görseli yaklaşık gösterilir. Ses işleme mikserde yapılır.",bg=self.PANEL,fg=self.MUTED,font=("Segoe UI",8)).pack(anchor="w",pady=(8,0))
        self.select_band(1); self.building=False

    def spin_grid(self,parent,var,lo,hi,step,col,callback):
        w=ttk.Spinbox(parent,textvariable=var,from_=lo,to=hi,increment=step,width=14,command=callback)
        w.grid(row=1,column=col,sticky="ew",padx=8,pady=(5,0)); w.bind("<Return>",lambda e:callback()); w.bind("<FocusOut>",lambda e:callback())
        return w

    def select_band(self,b):
        self.band_index=b; data=self.bands[b-1]
        allowed={1:("LCut","LShv","PEQ","VEQ"),2:("PEQ","VEQ"),3:("PEQ","VEQ"),4:("PEQ","VEQ","HShv","HCut")}[b]
        self.modebox.configure(values=allowed); self.mode.set(data["mode"])
        self.freq.set(f'{data["frequency"]:.1f}'); self.gain.set(f'{data["gain"]:.2f}'); self.q.set(f'{data["q"]:.1f}')
        self.gainspin.configure(state="disabled" if data["mode"] in ("LCut","HCut") else "normal")
        self.qspin.configure(state="normal" if data["mode"] in ("PEQ","VEQ") else "disabled")
        self.eqgraph.set_data(self.bands,b,self.hpf_on.get(),float(self.hpf_hz.get() or 80))

    def eq_change(self):
        if self.building or not self.doc:return
        try:
            b=self.band_index; old=self.bands[b-1]
            mode=self.mode.get() or old["mode"]
            self.doc.set_eq_band(self.selected,b,mode,float(self.freq.get()),float(self.gain.get()),float(self.q.get()))
            self.bands[b-1]=self.doc.eq_band(self.selected,b)
            self.eqgraph.set_data(self.bands,b,self.hpf_on.get(),float(self.hpf_hz.get() or 80))
            self.gainspin.configure(state="disabled" if mode in ("LCut","HCut") else "normal")
            self.qspin.configure(state="normal" if mode in ("PEQ","VEQ") else "disabled")
            self.status.configure(text=f"CH {self.selected:02d} · EQ band {b} değiştirildi · Henüz diske kaydedilmedi")
        except (ValueError,tk.TclError) as e:self.status.configure(text="EQ değeri uygulanmadı: "+str(e))

    def change_eq(self,frequency=None,gain=None):
        if self.building:return
        b=self.band_index; old=self.bands[b-1]
        if frequency is not None:self.freq.set(f"{frequency:.1f}")
        if gain is not None:self.gain.set(f"{gain:.2f}")
        self.eq_change()

    def eq_toggle(self):
        self.doc.set_eq_enabled(self.selected,self.eq_on.get())
        self.refresh_tree()
        self.status.configure(text=f"CH {self.selected:02d} · EQ {'ON' if self.eq_on.get() else 'OFF'}")

    def hpf_change(self):
        try:
            hz=float(self.hpf_hz.get()); self.doc.set_hpf(self.selected,self.hpf_on.get(),hz)
            self.eqgraph.set_data(self.bands,self.band_index,self.hpf_on.get(),hz)
            self.status.configure(text=f"CH {self.selected:02d} · Input low cut {hz:.0f} Hz")
        except (ValueError,tk.TclError) as e:self.status.configure(text="HPF uygulanmadı: "+str(e))

    def build_comp(self,n):
        self.building=True; v=self.doc.dynamics(n); self.comp_enabled=tk.BooleanVar(value=v["enabled"])
        self.comp_mode=tk.StringVar(value=v["mode"]); self.detector=tk.StringVar(value=v["detector"]); self.envelope=tk.StringVar(value=v["envelope"])
        bar=tk.Frame(self.cmppage,bg=self.PANEL); bar.pack(fill="x",pady=(0,8))
        ttk.Checkbutton(bar,text="DYNAMICS IN / OUT",variable=self.comp_enabled,command=self.comp_change).pack(side="left")
        for label,var,values in (("PROCESSOR",self.comp_mode,("COMP","EXP")),("DETECTOR",self.detector,("PEAK","RMS")),("ENVELOPE",self.envelope,("LOG","LIN"))):
            tk.Label(bar,text=label,bg=self.PANEL,fg=self.MUTED).pack(side="left",padx=(18,5))
            box=ttk.Combobox(bar,textvariable=var,values=values,state="readonly",width=9); box.pack(side="left")
            box.bind("<<ComboboxSelected>>",lambda e:self.comp_change())
        self.compgraph=DynamicsGraph(self.cmppage,height=300); self.compgraph.pack(fill="x",pady=(0,12))
        panel=tk.Frame(self.cmppage,bg=self.CARD,padx=10,pady=12); panel.pack(fill="both",expand=True)
        self.cv={k:tk.StringVar(value=f'{v[k]:.1f}' if k not in ("makeup","knee") else f'{v[k]:.2f}' if k=="makeup" else f'{v[k]:.0f}') for k in ("threshold","ratio","attack","hold","release","makeup","knee")}
        specs=(("THRESHOLD · dB","threshold",-60,0,.5),("RATIO","ratio",1,100,None),("ATTACK · ms","attack",0,120,.1),("HOLD · ms","hold",.02,2000,.1),("RELEASE · ms","release",5,4000,1),("MAKEUP GAIN · dB","makeup",0,24,.1),("KNEE","knee",0,5,1))
        for i,(label,key,lo,hi,step) in enumerate(specs):
            r,c=divmod(i,4); box=tk.Frame(panel,bg=self.CARD); box.grid(row=r,column=c,sticky="nsew",padx=6,pady=5)
            tk.Label(box,text=label,bg=self.CARD,fg=self.MUTED,font=("Segoe UI Semibold",8)).pack(anchor="w")
            if key=="ratio":
                widget=ttk.Combobox(box,textvariable=self.cv[key],values=tuple(str(x) for x in RATIOS),state="readonly")
                widget.pack(fill="x",pady=(5,0)); widget.bind("<<ComboboxSelected>>",lambda e:self.comp_change())
            else:
                widget=ttk.Spinbox(box,textvariable=self.cv[key],from_=lo,to=hi,increment=step,width=13,command=self.comp_change)
                widget.pack(fill="x",pady=(5,0)); widget.bind("<Return>",lambda e:self.comp_change()); widget.bind("<FocusOut>",lambda e:self.comp_change())
        for c in range(4):panel.columnconfigure(c,weight=1)
        tk.Label(self.cmppage,text="Bu grafik threshold / ratio / knee üzerinden hesaplanan statik transfer eğrisidir; canlı gain-reduction metre değildir.",bg=self.PANEL,fg=self.MUTED,font=("Segoe UI",8)).pack(anchor="w",pady=(8,0))
        self.compgraph.set_data(v["threshold"],v["ratio"],v["knee"]); self.building=False

    def comp_change(self):
        if self.building or not self.doc:return
        try:
            v={"enabled":self.comp_enabled.get(),"mode":self.comp_mode.get(),"detector":self.detector.get(),"envelope":self.envelope.get(),**{k:float(x.get()) for k,x in self.cv.items()}}
            self.doc.set_dynamics(self.selected,v); current=self.doc.dynamics(self.selected)
            self.compgraph.set_data(current["threshold"],current["ratio"],current["knee"])
            self.refresh_tree(); self.status.configure(text=f"CH {self.selected:02d} · Compressor parametreleri değiştirildi · Henüz diske kaydedilmedi")
        except (ValueError,tk.TclError) as e:self.status.configure(text="Compressor değeri uygulanmadı: "+str(e))

    def build_raw(self,n):
        c=self.doc.channel(n)
        for label,value in (("PREAMP",c["preamp"]),("GATE",c["gate"]),("DYNAMICS",c["dyn"]),("EQ ENABLE",c["eq"])):
            box=tk.Frame(self.rawpage,bg=self.CARD,padx=10,pady=8); box.pack(fill="x",pady=4)
            tk.Label(box,text=label,bg=self.CARD,fg=self.MUTED,font=("Segoe UI Semibold",8)).pack(anchor="w")
            tk.Label(box,text=value or "—",bg=self.CARD,fg=self.FG,font=("Consolas",9),anchor="w").pack(anchor="w",pady=(4,0))
        for line in c["eq_bands"]:
            if line:tk.Label(self.rawpage,text=line,bg=self.PANEL,fg=self.FG,font=("Consolas",9),anchor="w").pack(anchor="w")

    def refresh_tree(self):
        n=self.selected;c=self.doc.channel(n);v=self.doc.dynamics(n)
        self.tree.item(str(n),values=(f'{n:02d}  {c["name"]}',"ON" if self.doc.eq_enabled(n) else "OFF","ON" if v["enabled"] else "OFF"))

    def rename(self,n):
        old=self.doc.channel(n)["name"]; win=tk.Toplevel(self); win.title(f"CH {n:02d} kanal adı")
        value=tk.StringVar(value=old); ttk.Label(win,text="Kanal adı").pack(padx=15,pady=8)
        entry=ttk.Entry(win,textvariable=value,width=30);entry.pack(padx=15,pady=5);entry.focus_set()
        def apply():
            try:self.doc.rename(n,value.get());win.destroy();self.refresh_tree();self.render(n)
            except Exception as e:messagebox.showerror("Kanal adı",str(e),parent=win)
        ttk.Button(win,text="Uygula",command=apply).pack(pady=10);entry.bind("<Return>",lambda e:apply())

    def save_as(self):
        target=self.doc
        default_name=Path(target.path or ("STAGEMIX_BLANK.scn" if self.is_blank else "show.scn")).stem+"_edited.scn"
        path=filedialog.asksaveasfilename(defaultextension=".scn",initialfile=default_name,filetypes=[("X32 Scene","*.scn")])
        if not path:return
        try:
            size=target.save_verified(path);target.path=path
            messagebox.showinfo("Kaydedildi",f"SCN yazıldı ve yeniden okundu: {size:,} byte.\nDosya strip ayarlarını ve Main L/R GEQ insertini içerir; global routing, output patch ve DCA'yı resetlemez. Firmware uyumluluğu gerçek mikserde doğrulanmalıdır.")
            self.status.configure(text=f"Kaydedildi ve yeniden okundu · {path}")
        except Exception as e:messagebox.showerror("Kaydetme hatası",str(e))

    def export_usb(self):
        target=self.doc
        folder=filedialog.askdirectory(title="USB hedef klasörü")
        if not folder:return
        base=Path(target.path or ("STAGEMIX_BLANK.scn" if self.is_blank else "STAGEMIX.scn")).stem
        name=re.sub(r"[^A-Za-z0-9_-]","_",base)[:16] or "STAGEMIX"
        path=str(Path(folder)/(name+"_01.scn"))
        try:
            size=target.save_verified(path);messagebox.showinfo("USB aktarımı",f"Dosya yazıldı ve yeniden okundu: {size:,} byte.\nStrip ayarlarıyla sınırlıdır; global routing, output patch ve DCA resetlenmez. USB ve firmware davranışı gerçek konsolda doğrulanmalıdır.")
        except Exception as e:messagebox.showerror("USB aktarım hatası",str(e))


if __name__ == "__main__":
    StageMixApp().mainloop()
