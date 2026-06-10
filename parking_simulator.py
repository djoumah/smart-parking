"""
Smart Parking Simulator — University of Sharjah
S1: Traditional | S2: Minimalist | S3: Adaptive Threshold 49%
Modele realiste : duree de stationnement moyenne 2-4h
30 jours x 1440 min/jour = 43 200 ticks
Author: Djouher Mahni — UMMTO / University of Sharjah

Usage:
  python parking_simulator.py                        # config par defaut (5 etages x 100 places)
  python parking_simulator.py --floors 10 --spots 200  # scalabilite : 10 etages x 200 places
  python parking_simulator.py --floors 3 --spots 50 --days 7
  python parking_simulator.py --threshold 60          # changer le seuil S3
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import os, time, argparse
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, BarColumn, TextColumn, TimeElapsedColumn, SpinnerColumn
from rich.rule import Rule
from rich import box

# ───────────────────────────────────────────────
# ARGUMENTS LIGNE DE COMMANDE
# ───────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(description='Smart Parking Simulator — University of Sharjah')
    parser.add_argument('--floors',    type=int,   default=5,    help='Nombre d\'etages (defaut: 5)')
    parser.add_argument('--spots',     type=int,   default=100,  help='Places par etage (defaut: 100)')
    parser.add_argument('--threshold', type=int,   default=49,   help='Seuil S3 en vehicules (defaut: 49)')
    parser.add_argument('--days',      type=int,   default=30,   help='Jours de simulation (defaut: 30)')
    parser.add_argument('--power',     type=float, default=5.0,  help='Watts par LED (defaut: 5W)')
    return parser.parse_args()

args = parse_args()

# ───────────────────────────────────────────────
# CONFIGURATION (depuis arguments)
# ───────────────────────────────────────────────
FLOORS        = args.floors
SPOTS         = args.spots
TOTAL_SPOTS   = FLOORS * SPOTS
POWER_PER_LED = args.power
MAX_POWER     = TOTAL_SPOTS * POWER_PER_LED
# Seuil S3 : par défaut 49% des places de l'étage, ou valeur fixée
THRESHOLD     = args.threshold if args.threshold != 49 else max(1, int(SPOTS * 0.49))
CO2_FACTOR    = 0.475
ENERGY_COST   = 0.08
SIM_DAYS      = args.days
MINUTES_PER_DAY = 1440
TOTAL_STEPS   = SIM_DAYS * MINUTES_PER_DAY

# Arrivées calibrées dynamiquement selon la taille du parking
# Objectif : atteindre ~85% d'occupation en heures de pointe
# Formule : TOTAL_SPOTS * 0.85 / duree_moy_h => arrivées/heure en pic
_dur_moy_h = 4.0  # 4h de stationnement moyen
_peak_arr   = int(TOTAL_SPOTS * 0.85 / _dur_moy_h)  # arrivées/heure au pic
_SCALE      = _peak_arr / 180  # facteur vs config de base (180/h en pic)

ARRIVALS_PER_HOUR = {
     0: 0,                    1: 0,                    2: 0,
     3: 0,                    4: 0,                    5: int(5*_SCALE),
     6: int(60*_SCALE),       7: int(150*_SCALE),      8: int(180*_SCALE),
     9: int(120*_SCALE),     10: int(60*_SCALE),       11: int(40*_SCALE),
    12: int(60*_SCALE),      13: int(40*_SCALE),       14: int(30*_SCALE),
    15: int(30*_SCALE),      16: int(50*_SCALE),       17: int(80*_SCALE),
    18: int(30*_SCALE),      19: int(10*_SCALE),       20: int(5*_SCALE),
    21: int(2*_SCALE),       22: max(1,int(1*_SCALE)), 23: 0
}

STAY_DURATION = {
     0:240, 1:240, 2:240, 3:240, 4:180, 5:120,
     6:120, 7:180, 8:240, 9:240,10:180,11:180,
    12:90, 13:120,14:180,15:180,16:120,17:90,
    18:60, 19:60, 20:60, 21:60, 22:60, 23:60
}

# ───────────────────────────────────────────────
# ENVIRONNEMENT
# ───────────────────────────────────────────────
class ParkingEnv:
    def __init__(self, seed):
        self.rng   = np.random.default_rng(seed)
        self.spots = np.zeros((FLOORS, SPOTS), dtype=np.int32)  # 0=libre, >0=minutes restantes
        self.occ   = np.zeros(FLOORS, dtype=np.int32)
        self.total = 0

    @property
    def pct(self): return self.total / TOTAL_SPOTS * 100

    @property
    def free_per_floor(self): return SPOTS - self.occ

    def tick(self):
        """Decrement timers, libere spots expires."""
        expired = (self.spots > 0) & (self.spots <= 1)
        freed = expired.sum()
        self.spots[expired] = 0
        for f in range(FLOORS):
            self.occ[f] = int((self.spots[f] > 0).sum())
        self.total = int(self.occ.sum())
        self.spots[self.spots > 1] -= 1
        return freed

    def place(self, floor, duration_min):
        free = np.where(self.spots[floor] == 0)[0]
        if not len(free): return False
        s = self.rng.choice(free)
        self.spots[floor][s] = max(1, duration_min)
        self.occ[floor] += 1
        self.total      += 1
        return True

    def place_random(self, duration_min):
        avail = [f for f in range(FLOORS) if self.occ[f] < SPOTS]
        if not avail: return False
        f = self.rng.choice(avail)
        return self.place(f, duration_min)

# ───────────────────────────────────────────────
# CONTROLEUR S3
# ───────────────────────────────────────────────
class S3Controller:
    def __init__(self):
        self.blocked = set(); self.queue = []; self.drain = -1

    def update(self, env):
        occ = env.occ
        if self.drain!=-1 and occ[self.drain]<THRESHOLD:
            self.blocked.discard(self.drain)
            if self.drain in self.queue: self.queue.remove(self.drain)
            self.drain=-1
        if self.drain!=-1 and occ[self.drain]>=SPOTS:
            self.drain=-1
            # Priorité structurelle : étage le plus bas (index min) non-saturé
            for c in sorted(self.queue):
                if occ[c]<SPOTS:
                    self.drain=c; self.blocked.discard(c)
                    if c in self.queue: self.queue.remove(c)
                    return c
                else:
                    if c in self.queue: self.queue.remove(c)
                    self.blocked.discard(c)
            return -1
        for f in range(FLOORS):
            if occ[f]>=THRESHOLD and occ[f]<SPOTS and f not in self.blocked and f!=self.drain:
                self.blocked.add(f)
                if f not in self.queue: self.queue.append(f)
            if occ[f]<THRESHOLD and f in self.blocked:
                self.blocked.discard(f)
                if f in self.queue: self.queue.remove(f)
        if self.drain!=-1: return self.drain
        free=[(f,occ[f]) for f in range(FLOORS) if occ[f]<THRESHOLD and occ[f]<SPOTS]
        if free: return min(free,key=lambda x:x[1])[0]
        # Priorité structurelle : étage le plus bas (index min) non-saturé
        for c in sorted(self.queue):
            if occ[c]<SPOTS:
                self.drain=c; self.blocked.discard(c)
                if c in self.queue: self.queue.remove(c)
                return c
            else:
                if c in self.queue: self.queue.remove(c)
                self.blocked.discard(c)
        return -1

# ───────────────────────────────────────────────
# PUISSANCE
# ───────────────────────────────────────────────
def pw1(env): return float(MAX_POWER)
def pw2(env): return float((TOTAL_SPOTS-env.total)*POWER_PER_LED)
def pw3(env, drain):
    if drain==-1: return 0.0
    return float(max(0,SPOTS-env.occ[drain])*POWER_PER_LED)

# ───────────────────────────────────────────────
# SIMULATION
# ───────────────────────────────────────────────
def run(console):
    rng = np.random.default_rng(42)
    e1=ParkingEnv(1); e2=ParkingEnv(2); e3=ParkingEnv(3)
    ctrl=S3Controller()
    cum1=cum2=cum3=0.0
    TICK_H=1/60
    records=[]; daily=[]
    d1=d2=d3=0.0; occ3_day=[]

    console.print(); console.print(Rule("[bold cyan]SIMULATION EN COURS[/bold cyan]"))

    with Progress(
        SpinnerColumn(style="cyan"),
        TextColumn("[bold cyan]{task.description}"),
        BarColumn(bar_width=46,style="cyan",complete_style="bright_cyan"),
        TextColumn("[white]{task.percentage:>5.1f}%"),
        TextColumn("•"), TimeElapsedColumn(),
        console=console, refresh_per_second=8,
    ) as prog:
        task=prog.add_task(f"[cyan]{SIM_DAYS}j x 1440min = {TOTAL_STEPS:,} ticks",total=TOTAL_STEPS)

        for step in range(TOTAL_STEPS):
            day  = step // MINUTES_PER_DAY
            md   = step %  MINUTES_PER_DAY
            hour = md  // 60
            dow  = day %  7

            # Nombre d'arrivees cette minute
            base_arr = ARRIVALS_PER_HOUR[hour] / 60.0
            if dow >= 5: base_arr *= 0.35   # weekend
            n_arr = rng.poisson(max(0.0, base_arr))

            # Duree de stationnement (distribution normale autour de la moyenne)
            mean_dur = STAY_DURATION[hour]
            dur = int(max(15, rng.normal(mean_dur, mean_dur*0.3)))

            # Tick (departs naturels par expiration)
            e1.tick(); e2.tick(); e3.tick()

            # Arrivees S1
            for _ in range(n_arr): e1.place_random(dur)
            p1=pw1(e1); e_1=p1*TICK_H; cum1+=e_1; d1+=e_1

            # Arrivees S2
            for _ in range(n_arr): e2.place_random(dur)
            p2=pw2(e2); e_2=p2*TICK_H; cum2+=e_2; d2+=e_2

            # Arrivees S3
            for _ in range(n_arr):
                t=ctrl.update(e3)
                if t!=-1: e3.place(t,dur)
                elif e3.total<TOTAL_SPOTS: e3.place_random(dur)
            ctrl.update(e3)
            p3=pw3(e3,ctrl.drain); e_3=p3*TICK_H; cum3+=e_3; d3+=e_3
            occ3_day.append(e3.pct)

            if md%60==0:
                records.append({
                    'day':day+1,'hour':hour,'step':step,
                    'occ_s1':e1.pct,'occ_s2':e2.pct,'occ_s3':e3.pct,
                    'power_s1':p1,'power_s2':p2,'power_s3':p3,
                    'cum_kwh_s1':cum1/1000,'cum_kwh_s2':cum2/1000,'cum_kwh_s3':cum3/1000,
                    'drain':ctrl.drain,'blocked':len(ctrl.blocked),
                })
            if md==MINUTES_PER_DAY-1:
                daily.append({'day':day+1,
                    'kwh_s1':d1/1000,'kwh_s2':d2/1000,'kwh_s3':d3/1000,
                    'avg_occ':np.mean(occ3_day),'peak_occ':max(occ3_day)})
                d1=d2=d3=0.0; occ3_day=[]
            prog.advance(task)

    return pd.DataFrame(records),pd.DataFrame(daily),{'c1':cum1,'c2':cum2,'c3':cum3}

# ───────────────────────────────────────────────
# AFFICHAGE TERMINAL
# ───────────────────────────────────────────────
def show_results(df, df_d, totals, console):
    t1=totals['c1']/1000; t2=totals['c2']/1000; t3=totals['c3']/1000
    s2=t1-t2; s3=t1-t3; s32=t2-t3
    p2=s2/t1*100 if t1>0 else 0
    p3=s3/t1*100 if t1>0 else 0
    p32=s32/t2*100 if t2>0 else 0
    F=365/SIM_DAYS
    a1=t1*F; a2=t2*F; a3=t3*F

    console.print(); console.print(Rule("[bold green]RESULTATS DE SIMULATION[/bold green]"))

    tb=Table(title=f"Energie — {SIM_DAYS} jours | 500 places | 5W/LED",
             box=box.DOUBLE_EDGE,border_style="cyan",
             header_style="bold white on dark_blue",title_style="bold cyan",show_lines=True)
    tb.add_column("Metrique",style="bold white",width=30)
    tb.add_column("S1 Traditionnel",style="blue",justify="right",width=17)
    tb.add_column("S2 Minimaliste",style="green",justify="right",width=16)
    tb.add_column("S3 Seuil Adapt.",style="magenta",justify="right",width=17)
    tb.add_column("Best",style="bold yellow",justify="center",width=8)
    tb.add_row("LEDs actives (max)","500/500","~libres seult.","0→100*","S3")
    tb.add_row(f"Energie {SIM_DAYS}j (kWh)",f"{t1:,.2f}",f"{t2:,.2f}",f"{t3:,.2f}","S3")
    tb.add_row("Projection annuelle (kWh)",f"{a1:,.1f}",f"{a2:,.1f}",f"{a3:,.1f}","S3")
    tb.add_row("CO2/an (kg)",f"{a1*CO2_FACTOR:,.1f}",f"{a2*CO2_FACTOR:,.1f}",f"{a3*CO2_FACTOR:,.1f}","S3")
    tb.add_row("Cout/an ($)",f"${a1*ENERGY_COST:,.1f}",f"${a2*ENERGY_COST:,.1f}",f"${a3*ENERGY_COST:,.1f}","S3")
    console.print(tb); console.print()

    tb2=Table(title="Economies Energetiques",box=box.ROUNDED,border_style="green",
              header_style="bold white on dark_green",title_style="bold green",show_lines=True)
    tb2.add_column("Comparaison",style="bold white",width=26)
    tb2.add_column(f"Eco {SIM_DAYS}j (kWh)",justify="right",width=14)
    tb2.add_column("Eco annuelle (kWh)",justify="right",width=18)
    tb2.add_column("Reduction (%)",justify="right",width=14)
    tb2.add_column("CO2 evite/an (kg)",justify="right",width=17)
    tb2.add_column("Gain fin./an ($)",justify="right",width=15)
    tb2.add_row("S2 vs S1",
        f"[green]{s2:,.2f}[/green]",f"[green]{s2*F:,.1f}[/green]",
        f"[green]{p2:.1f}%[/green]",f"[green]{s2*F*CO2_FACTOR:,.0f}[/green]",
        f"[green]${s2*F*ENERGY_COST:,.0f}[/green]")
    tb2.add_row("S3 vs S1",
        f"[bold magenta]{s3:,.2f}[/bold magenta]",f"[bold magenta]{s3*F:,.1f}[/bold magenta]",
        f"[bold magenta]{p3:.1f}%[/bold magenta]",f"[bold magenta]{s3*F*CO2_FACTOR:,.0f}[/bold magenta]",
        f"[bold magenta]${s3*F*ENERGY_COST:,.0f}[/bold magenta]")
    tb2.add_row("S3 vs S2 (gain supp.)",
        f"[bold yellow]{s32:,.2f}[/bold yellow]",f"[bold yellow]{s32*F:,.1f}[/bold yellow]",
        f"[bold yellow]{p32:.1f}%[/bold yellow]",f"[bold yellow]{s32*F*CO2_FACTOR:,.0f}[/bold yellow]",
        f"[bold yellow]${s32*F*ENERGY_COST:,.0f}[/bold yellow]")
    console.print(tb2); console.print()

    z=(df['power_s3']==0).sum(); N=len(df)
    tb3=Table(title="Comportement S3 — Seuil Adaptatif 49%",box=box.ROUNDED,
              border_style="magenta",header_style="bold white on dark_magenta",
              title_style="bold magenta",show_lines=True)
    tb3.add_column("Indicateur",style="bold white",width=36)
    tb3.add_column("Valeur",style="bold magenta",justify="right",width=22)
    tb3.add_column("Interpretation",style="dim white",width=28)
    tb3.add_row("Heures a 0W (tout eteint)",f"{z}/{N} ({z/N*100:.1f}%)","LEDs OFF — economie max")
    tb3.add_row("Drainage actif (% du temps)",f"{(df['drain']>=0).mean()*100:.1f}%","LEDs ON sur 1 etage")
    tb3.add_row("Etages bloques en moyenne",f"{df['blocked'].mean():.2f}/5","Au-dessus seuil 49%")
    tb3.add_row("Occupation moyenne S3 (%)",f"{df['occ_s3'].mean():.1f}%","Occupation globale")
    tb3.add_row("Occupation pic S3 (%)",f"{df['occ_s3'].max():.1f}%","Maximum observe")
    tb3.add_row("Puissance max S3 (W)",f"{df['power_s3'].max():.0f} W",f"vs {MAX_POWER}W S1")
    console.print(tb3); console.print()

    console.print(Rule("[bold cyan]DETAIL PAR JOUR[/bold cyan]")); console.print()
    tb4=Table(title=f"Consommation journaliere — {SIM_DAYS} jours",
              box=box.SIMPLE_HEAVY,border_style="cyan",
              header_style="bold white on grey23",show_lines=False)
    tb4.add_column("Jour",justify="center",width=6)
    tb4.add_column("S1(kWh)",style="blue",justify="right",width=11)
    tb4.add_column("S2(kWh)",style="green",justify="right",width=11)
    tb4.add_column("S3(kWh)",style="magenta",justify="right",width=11)
    tb4.add_column("Eco S3/S1(%)",style="yellow",justify="right",width=14)
    tb4.add_column("Occ moy%",style="cyan",justify="right",width=10)
    tb4.add_column("Occ pic%",style="cyan",justify="right",width=10)
    for _,r in df_d.iterrows():
        d1v,d2v,d3v=r['kwh_s1'],r['kwh_s2'],r['kwh_s3']
        eco=(d1v-d3v)/d1v*100 if d1v>0 else 0
        dow=int(r['day'])%7
        lbl=f"[dim]J{int(r['day']):02d}[/dim]" if dow>=5 else f"J{int(r['day']):02d}"
        tb4.add_row(lbl,f"{d1v:.3f}",f"{d2v:.3f}",
                    f"[bold]{d3v:.3f}[/bold]",
                    f"[bold yellow]{eco:.1f}%[/bold yellow]",
                    f"{r['avg_occ']:.1f}%",f"{r['peak_occ']:.1f}%")
    console.print(tb4)
    console.print("[dim]  (weekends = jours 6,7,13,14,20,21,27,28)[/dim]"); console.print()

    console.print(Panel(
        f"[bold cyan]VERDICT FINAL — {SIM_DAYS} jours de simulation realiste[/bold cyan]\n"
        f"[white]University of Sharjah | 500 places | 5 etages | 5W/LED[/white]\n\n"
        f"[green]S3 Seuil Adaptatif 49% est la meilleure strategie :[/green]\n\n"
        f"  [magenta]*[/magenta] Economise [bold magenta]{p3:.1f}%[/bold magenta] energie vs Traditionnel (S1)\n"
        f"  [magenta]*[/magenta] [bold magenta]{p32:.1f}%[/bold magenta] plus efficace que Minimaliste (S2)\n"
        f"  [magenta]*[/magenta] Projection annuelle : [bold magenta]{a3:.1f} kWh[/bold magenta] (vs {a1:.1f} kWh S1)\n"
        f"  [magenta]*[/magenta] CO2 evite vs S1 : [bold magenta]{s3*F*CO2_FACTOR:,.0f} kg/an[/bold magenta]\n"
        f"  [magenta]*[/magenta] Gain financier vs S2 : [bold magenta]${s32*F*ENERGY_COST:,.0f}/an[/bold magenta]\n"
        f"  [magenta]*[/magenta] LEDs a 0W : [bold magenta]{z/N*100:.1f}%[/bold magenta] du temps\n\n"
        f"[dim]{SIM_DAYS}j x 1440min = {TOTAL_STEPS:,} ticks | Profil universitaire Sharjah[/dim]",
        title="[bold yellow]RESULTATS FINAUX[/bold yellow]",border_style="yellow",padding=(0,2)
    ))
    return {'a1':a1,'a2':a2,'a3':a3,'p3':p3,'p32':p32,
            's3_ann':s3*F,'s32_ann':s32*F,'z_pct':z/N*100}

# ───────────────────────────────────────────────
# TABLEAU SYNTHESE PNG
# ───────────────────────────────────────────────
def make_summary_table(stats, df, out_dir, console):
    import matplotlib.patches as mpatches

    a1,a2,a3 = stats['a1'],stats['a2'],stats['a3']
    p2  = (a1-a2)/a1*100
    p3  = (a1-a3)/a1*100
    p32 = (a2-a3)/a2*100
    z_pct = stats['z_pct']
    drain_pct = (df['drain']>=0).mean()*100

    # Nb moyen de LEDs actives par stratégie
    avg_leds_s2 = (TOTAL_SPOTS - df['occ_s2'].mean()/100*TOTAL_SPOTS) if 'occ_s2' in df.columns else 0
    s2_leds_pct = (1 - df['occ_s2'].mean()/100)*100  # % places libres allumées S2

    rows = [
        ["Énergie annuelle (kWh)",     f"{a1:,.0f}",               f"{a2:,.0f}",             f"{a3:,.0f}",           f"−{p2:.1f}%",  f"−{p3:.1f}%"],
        ["CO₂ annuel (kg)",            f"{a1*CO2_FACTOR:,.0f}",    f"{a2*CO2_FACTOR:,.0f}",  f"{a3*CO2_FACTOR:,.0f}",f"−{p2:.1f}%",  f"−{p3:.1f}%"],
        ["Coût annuel ($)",            f"${a1*ENERGY_COST:,.0f}",  f"${a2*ENERGY_COST:,.0f}",f"${a3*ENERGY_COST:,.0f}",f"−{p2:.1f}%",f"−{p3:.1f}%"],
        ["LEDs allumées simultanément",f"{TOTAL_SPOTS} LED",       f"~{int(s2_leds_pct)}% des LED", f"1 étage seulement", f"−{100-int(s2_leds_pct)}%", f"−{100-int(drain_pct):.0f}%"],
        ["Heures à 0W (tout éteint)",  "Jamais",                   "Jamais",                 f"{z_pct:.0f}% du temps","—",            f"+{z_pct:.0f}pp vs S1"],
        ["Économie énergie vs S1",     "—",                        f"{p2:.1f}%",             f"{p3:.1f}%",            "—",            "—"],
        ["Économie énergie vs S2",     "—",                        "—",                      f"{p32:.1f}%",           "—",            "—"],
    ]
    cols = ["Métrique", "S1 Traditionnel", "S2 Minimaliste", "S3 Seuil Adapt.", "S2 vs S1", "S3 vs S1"]

    BG    = '#0d1117'; HDR   = '#1e3a5f'; R1 = '#111827'; R2 = '#0d1117'
    S1C   = '#3b82f6'; S2C   = '#22c55e'; S3C = '#a78bfa'
    SAVC  = '#f59e0b'; TXT   = '#e2e8f0'; DIM = '#64748b'

    fig, ax = plt.subplots(figsize=(11, 5.2))
    fig.patch.set_facecolor(BG); ax.set_facecolor(BG); ax.axis('off')

    fig.text(0.5, 0.97,
             f"Smart Parking — University of Sharjah  |  Résultats Simulation {SIM_DAYS} jours",
             ha='center', va='top', fontsize=11, fontweight='bold', color=TXT, fontfamily='monospace')
    fig.text(0.5, 0.90,
             f"500 places · 5 étages · 5W/LED · {TOTAL_STEPS:,} ticks  |  S3 : LEDs ON sur 1 étage seulement pendant la phase de drainage",
             ha='center', va='top', fontsize=7.5, color=DIM, fontfamily='monospace')

    cw = [0.27, 0.14, 0.14, 0.17, 0.13, 0.13]
    cx = [0.01]
    for w in cw[:-1]: cx.append(cx[-1]+w)

    row_h = 0.105; top = 0.84

    # Header
    for i,(col,w,x) in enumerate(zip(cols,cw,cx)):
        rect = mpatches.FancyBboxPatch((x, top), w-0.005, row_h,
            boxstyle="round,pad=0.004", facecolor=HDR, edgecolor='#2d4a6e', lw=0.8,
            transform=fig.transFigure, clip_on=False)
        fig.add_artist(rect)
        cc = S1C if 'S1' in col else S2C if 'S2' in col else S3C if 'S3' in col else SAVC if 'vs' in col else TXT
        fig.text(x+w/2-0.0025, top+row_h/2, col,
                 ha='center', va='center', fontsize=8.5, fontweight='bold',
                 color=cc, fontfamily='monospace', transform=fig.transFigure)

    # Rows
    for r, row in enumerate(rows):
        y = top - (r+1)*row_h - 0.005
        bg = R1 if r%2==0 else R2
        for i,(val,w,x) in enumerate(zip(row,cw,cx)):
            # Fond S3 colonne
            fc = '#1a1040' if i==3 and val not in ['—',''] else bg
            ec = S3C       if i==3 and val not in ['—',''] else '#1e293b'
            lw = 1.0       if i==3 and val not in ['—',''] else 0.4
            rect = mpatches.FancyBboxPatch((x, y), w-0.005, row_h-0.005,
                boxstyle="round,pad=0.003", facecolor=fc, edgecolor=ec, linewidth=lw,
                transform=fig.transFigure, clip_on=False)
            fig.add_artist(rect)

            if i==0:       cc,fw = TXT,'bold'
            elif i==1:     cc,fw = S1C,'normal'
            elif i==2:     cc,fw = S2C,'normal'
            elif i==3:     cc,fw = S3C,'bold'
            elif val.startswith('−') and val!='—': cc,fw = SAVC,'bold'
            else:          cc,fw = DIM,'normal'

            fig.text(x+w/2-0.0025, y+row_h/2-0.002, val,
                     ha='center', va='center', fontsize=8.5, fontweight=fw,
                     color=cc, fontfamily='monospace', transform=fig.transFigure, zorder=3)

    # Badge verdict
    fig.text(0.01, 0.02,
             f"S3 économise {p3:.1f}% vs S1  ·  {p32:.1f}% vs S2  ·  LEDs à 0W pendant {z_pct:.0f}% du temps",
             ha='left', va='bottom', fontsize=8, color=S3C, fontweight='bold', fontfamily='monospace')

    path = os.path.join(out_dir, 'tableau_synthese.png')
    plt.savefig(path, dpi=180, bbox_inches='tight', facecolor=BG, edgecolor='none')
    plt.close(fig)
    console.print(f"  [green]tableau_synthese.png[/green]")


# ───────────────────────────────────────────────
# GRAPHIQUES
# ───────────────────────────────────────────────
C={'S1':'#3b82f6','S2':'#22c55e','S3':'#a78bfa',
   'bg':'#0d1117','card':'#111827','text':'#e2e8f0','grid':'#1e293b'}

def sax(ax,title='',xl='',yl=''):
    ax.set_facecolor(C['card']); ax.tick_params(colors=C['text'],labelsize=7)
    for sp in ax.spines.values(): sp.set_color(C['grid'])
    ax.xaxis.label.set_color(C['text']); ax.yaxis.label.set_color(C['text'])
    ax.title.set_color(C['text']); ax.grid(True,color=C['grid'],lw=0.5,alpha=0.6)
    if title: ax.set_title(title,fontsize=9,fontweight='bold',pad=6)
    if xl: ax.set_xlabel(xl,fontsize=8)
    if yl: ax.set_ylabel(yl,fontsize=8)

def make_graphs(df,df_d,stats,out_dir,console):
    plt.rcParams.update({'font.family':'monospace','figure.facecolor':C['bg'],'text.color':C['text']})
    console.print(Rule("[bold cyan]GENERATION DES GRAPHIQUES[/bold cyan]")); console.print()
    xh=df['day']+df['hour']/24

    # ── Figure 1 : Vue 30 jours ──
    fig=plt.figure(figsize=(20,14),facecolor=C['bg'])
    fig.suptitle(f'Smart Parking Simulator — {SIM_DAYS}-Day Realistic Simulation | University of Sharjah\n'
                 f'S1: Traditional | S2: Minimalist | S3: Adaptive Threshold 49%',
                 fontsize=12,fontweight='bold',color=C['text'],y=0.99)
    gs=gridspec.GridSpec(3,3,figure=fig,hspace=0.50,wspace=0.38)

    ax1=fig.add_subplot(gs[0,:])
    ax1.plot(xh,df['power_s1'],color=C['S1'],lw=0.7,alpha=0.6,label='S1 Traditional')
    ax1.plot(xh,df['power_s2'],color=C['S2'],lw=0.7,alpha=0.8,label='S2 Minimalist')
    ax1.plot(xh,df['power_s3'],color=C['S3'],lw=1.0,label='S3 Adaptive Threshold')
    ax1.fill_between(xh,df['power_s3'],df['power_s1'],alpha=0.07,color=C['S3'])
    ax1.set_xlim(0,SIM_DAYS); ax1.set_xticks(range(0,SIM_DAYS+1,5))
    ax1.set_xticklabels([f'Day {d}' for d in range(0,SIM_DAYS+1,5)],fontsize=7)
    ax1.legend(fontsize=8,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'],loc='upper right')
    sax(ax1,f'Power Consumption Over {SIM_DAYS} Days (W)','Day','Power (W)')

    ax2=fig.add_subplot(gs[1,:2])
    ax2.plot(xh,df['cum_kwh_s1'],color=C['S1'],lw=1.5,label='S1')
    ax2.plot(xh,df['cum_kwh_s2'],color=C['S2'],lw=1.5,label='S2')
    ax2.plot(xh,df['cum_kwh_s3'],color=C['S3'],lw=2,label='S3')
    ax2.fill_between(xh,df['cum_kwh_s3'],df['cum_kwh_s1'],alpha=0.1,color=C['S3'])
    ax2.set_xlim(0,SIM_DAYS); ax2.set_xticks(range(0,SIM_DAYS+1,5))
    ax2.set_xticklabels([f'D{d}' for d in range(0,SIM_DAYS+1,5)],fontsize=7)
    ax2.legend(fontsize=8,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'])
    sax(ax2,'Cumulative Energy (kWh)','Day','kWh')

    ax3=fig.add_subplot(gs[1,2])
    ax3.plot(xh,df['occ_s3'],color=C['S3'],lw=0.8)
    ax3.axhline(49,color='#f59e0b',lw=1.2,ls='--',label='49% threshold')
    ax3.fill_between(xh,df['occ_s3'],alpha=0.2,color=C['S3'])
    ax3.set_xlim(0,SIM_DAYS); ax3.set_ylim(0,105)
    ax3.legend(fontsize=7,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'])
    sax(ax3,'S3 Occupancy (%)','Day','%')

    ax4=fig.add_subplot(gs[2,0])
    w=0.27; days=df_d['day']
    ax4.bar(days-w,df_d['kwh_s1'],w,color=C['S1'],label='S1',alpha=0.85)
    ax4.bar(days,  df_d['kwh_s2'],w,color=C['S2'],label='S2',alpha=0.85)
    ax4.bar(days+w,df_d['kwh_s3'],w,color=C['S3'],label='S3',alpha=0.85)
    ax4.legend(fontsize=7,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'])
    sax(ax4,'Daily Energy (kWh/day)','Day','kWh')

    ax5=fig.add_subplot(gs[2,1])
    sv1=df['cum_kwh_s1']-df['cum_kwh_s3']; sv2=df['cum_kwh_s2']-df['cum_kwh_s3']
    ax5.plot(xh,sv1,color=C['S1'],lw=1.5,label='S3 saves vs S1')
    ax5.plot(xh,sv2,color=C['S2'],lw=1.5,label='S3 saves vs S2')
    ax5.fill_between(xh,sv2,alpha=0.15,color=C['S2'])
    ax5.set_xlim(0,SIM_DAYS)
    ax5.legend(fontsize=7,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'])
    sax(ax5,'Cumulative Savings by S3 (kWh)','Day','kWh saved')

    ax6=fig.add_subplot(gs[2,2])
    av=[stats['a1'],stats['a2'],stats['a3']]
    bars=ax6.bar(['S1','S2','S3'],av,color=[C['S1'],C['S2'],C['S3']],edgecolor=C['grid'],width=0.5)
    for b,v in zip(bars,av):
        ax6.text(b.get_x()+b.get_width()/2,b.get_height()*1.02,f'{v:.0f}\nkWh',
                 ha='center',va='bottom',fontsize=7,color=C['text'])
    sax(ax6,'Annual Projection (kWh)','Strategy','kWh/year')

    fig.savefig(os.path.join(out_dir,'simulation_overview.png'),dpi=150,bbox_inches='tight',facecolor=C['bg'])
    plt.close(fig); console.print(f"  [green]simulation_overview.png[/green]")

    # ── Figure 2 : Profil 24h moyen ──
    fig2,axes2=plt.subplots(1,3,figsize=(18,5),facecolor=C['bg'])
    fig2.suptitle(f'Average 24h Profile — {SIM_DAYS}-day average | University of Sharjah',
                  fontsize=11,fontweight='bold',color=C['text'])
    hourly=df.groupby('hour').agg({'power_s1':'mean','power_s2':'mean','power_s3':'mean',
                                    'occ_s3':'mean','drain':lambda x:(x>=0).mean()*100}).reset_index()
    hrs=hourly['hour']
    axes2[0].set_facecolor(C['card'])
    axes2[0].plot(hrs,hourly['power_s1'],color=C['S1'],lw=2,label='S1')
    axes2[0].plot(hrs,hourly['power_s2'],color=C['S2'],lw=2,label='S2')
    axes2[0].plot(hrs,hourly['power_s3'],color=C['S3'],lw=2.5,label='S3')
    axes2[0].legend(fontsize=8,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'])
    axes2[0].set_xticks(range(0,24,2))
    axes2[0].set_xticklabels([f'{h:02d}h' for h in range(0,24,2)],fontsize=7)
    sax(axes2[0],'Avg Power by Hour (W)','Hour','W')
    axes2[1].set_facecolor(C['card'])
    axes2[1].fill_between(hrs,hourly['occ_s3'],alpha=0.3,color=C['S3'])
    axes2[1].plot(hrs,hourly['occ_s3'],color=C['S3'],lw=2)
    axes2[1].axhline(49,color='#f59e0b',lw=1.5,ls='--',label='49% threshold')
    axes2[1].legend(fontsize=8,facecolor=C['card'],edgecolor=C['grid'],labelcolor=C['text'])
    axes2[1].set_xticks(range(0,24,2))
    axes2[1].set_xticklabels([f'{h:02d}h' for h in range(0,24,2)],fontsize=7)
    sax(axes2[1],'S3 Avg Occupancy (%)','Hour','%')
    axes2[2].set_facecolor(C['card'])
    axes2[2].fill_between(hrs,hourly['drain'],alpha=0.3,color='#f59e0b')
    axes2[2].plot(hrs,hourly['drain'],color='#f59e0b',lw=2)
    axes2[2].set_xticks(range(0,24,2))
    axes2[2].set_xticklabels([f'{h:02d}h' for h in range(0,24,2)],fontsize=7)
    sax(axes2[2],'Drain Floor Active (% time)','Hour','%')
    fig2.tight_layout()
    fig2.savefig(os.path.join(out_dir,'hourly_profile.png'),dpi=150,bbox_inches='tight',facecolor=C['bg'])
    plt.close(fig2); console.print(f"  [green]hourly_profile.png[/green]")

    # ── Figure 3 : Projections annuelles ──
    fig3,ax3s=plt.subplots(1,3,figsize=(16,5),facecolor=C['bg'])
    fig3.suptitle(f'Annual Projections — Extrapolated from {SIM_DAYS}-day simulation',
                  fontsize=11,fontweight='bold',color=C['text'])
    av=[stats['a1'],stats['a2'],stats['a3']]
    for ax,(vals,title,unit) in zip(ax3s,[
        (av,'Annual Energy (kWh)','kWh/year'),
        ([v*CO2_FACTOR for v in av],'Annual CO2 (kg)','kg CO2/year'),
        ([v*ENERGY_COST for v in av],'Annual Cost ($)','$/year'),
    ]):
        ax.set_facecolor(C['card'])
        bars=ax.bar(['S1\nTrad.','S2\nMini.','S3\nAdapt.'],vals,
                    color=[C['S1'],C['S2'],C['S3']],edgecolor=C['grid'],width=0.5)
        for b,v in zip(bars,vals):
            ax.text(b.get_x()+b.get_width()/2,b.get_height()*1.02,
                    f'{v:,.1f}',ha='center',va='bottom',fontsize=8,color=C['text'],fontweight='bold')
        sax(ax,title,'Strategy',unit)
    fig3.tight_layout()
    fig3.savefig(os.path.join(out_dir,'annual_projections.png'),dpi=150,bbox_inches='tight',facecolor=C['bg'])
    plt.close(fig3); console.print(f"  [green]annual_projections.png[/green]")
    make_summary_table(stats, df, out_dir, console)
    console.print()

# ───────────────────────────────────────────────
# MAIN
# ───────────────────────────────────────────────
def main():
    # Dossier de sortie = même dossier que le script, sous-dossier simulation_results
    script_dir = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(script_dir, f'simulation_results_{FLOORS}f_{SPOTS}p')
    os.makedirs(out_dir, exist_ok=True)
    console=Console(width=102)
    console.print()
    console.print(Panel(
        f"[bold white]University of Sharjah Smart Parking Simulator[/bold white]\n\n"
        f"  [cyan]Strategies :[/cyan] S1 Traditionnel | S2 Minimaliste | S3 Seuil Adaptatif {int(THRESHOLD/SPOTS*100)}%\n"
        f"  [cyan]Duree      :[/cyan] {SIM_DAYS} jours x 1440 min = [bold]{TOTAL_STEPS:,}[/bold] ticks\n"
        f"  [cyan]Parking    :[/cyan] [bold]{TOTAL_SPOTS:,}[/bold] places | [bold]{FLOORS}[/bold] etages x [bold]{SPOTS}[/bold] places | {POWER_PER_LED}W/LED | [bold]{MAX_POWER:,.0f}W[/bold] max\n"
        f"  [cyan]Seuil S3   :[/cyan] {THRESHOLD} vehicules/etage ({int(THRESHOLD/SPOTS*100)}%)\n"
        f"  [cyan]Trafic     :[/cyan] Duree stationnement 90-240min | Profil pic 7h-19h\n"
        f"  [cyan]Profil     :[/cyan] Cycle universitaire Sharjah (weekends -65%)\n"
        f"  [cyan]Sortie     :[/cyan] Terminal + CSV (hourly+daily) + graphiques PNG",
        title=f"[bold cyan]SMART PARKING SIMULATOR — {FLOORS} étages × {SPOTS} places = {TOTAL_SPOTS:,} places[/bold cyan]",
        border_style="cyan",padding=(0,2)
    ))
    t0=time.time()
    df,df_d,totals=run(console)
    elapsed=time.time()-t0
    console.print(f"\n  [green]Simulation terminee en {elapsed:.1f}s ({TOTAL_STEPS/elapsed:.0f} ticks/s)[/green]")
    df.to_csv(os.path.join(out_dir,'hourly_data.csv'),index=False)
    df_d.to_csv(os.path.join(out_dir,'daily_data.csv'),index=False)
    console.print(f"  [green]hourly_data.csv ({len(df)} points — 1/heure)[/green]")
    console.print(f"  [green]daily_data.csv ({len(df_d)} jours)[/green]")
    stats=show_results(df,df_d,totals,console)
    make_graphs(df,df_d,stats,out_dir,console)
    console.print(Panel(
        f"  [bold cyan]Fichiers dans :[/bold cyan] [white]./{out_dir}/[/white]\n\n"
        f"  hourly_data.csv          {len(df)} lignes\n"
        f"  daily_data.csv           {len(df_d)} jours\n"
        f"  simulation_overview.png  vue 30 jours\n"
        f"  hourly_profile.png       profil 24h moyen\n"
        f"  annual_projections.png   projections annuelles\n"
        f"  [bold magenta]tableau_synthese.png     tableau simplifie des % d'economie[/bold magenta]",
        title="[bold green]SIMULATION COMPLETE[/bold green]",border_style="green",padding=(0,2)
    ))

if __name__=='__main__':
    main()
