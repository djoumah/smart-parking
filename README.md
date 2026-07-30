# Smart Parking Simulator — University of Sharjah

**S3 Adaptive Threshold Algorithm** | IoT Digital Twin | MQTT Architecture

---

## 📋 Table of Contents

- [Overview](#overview)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Command Reference](#command-reference)
- [Robustness Testing](#robustness-testing)
- [Output Files](#output-files)
- [Configuration Parameters](#configuration-parameters)
- [Architecture](#architecture)
- [Reproducing the Paper](#reproducing-the-paper)
- [Citation](#citation)

---

## 🔍 Overview

This simulator implements three parking management strategies for multi-floor parking facilities:

| Strategy | Description | Energy Profile |
|----------|-------------|----------------|
| **S1** Traditional | All LEDs always ON | Constant 2500 W (500 spaces) |
| **S2** Minimalist | LEDs ON only on free spots | Variable 1160–2500 W |
| **S3** Adaptive Threshold (49%) | LEDs ON only on 1 drainage floor | 0 W + brief spikes (≤250 W) |

**Key results (Config. A: 5×100 = 500 spaces, seed 42):**
- S3 achieves **99.8%** energy savings vs S1
- S3 consumes only **45 kWh/year** vs 21,900 kWh (S1)
- LEDs remain at **0 W during 96%** of simulation time

> **Note on S2.** S2 lights exactly the free spaces, so its savings rate equals the
> *mean* occupancy rate by construction. Mean occupancy over 30 days (nights and
> weekends included) is 10.8%, hence 10.8% savings — not to be confused with the
> *peak* occupancy of ~54%.

---

## 📦 Requirements

```bash
Python >= 3.8
numpy
pandas
matplotlib
rich
```

---

## ⚙️ Installation

```bash
# Clone the repository
git clone https://github.com/djouher-mahni/smart-parking-s3.git
cd smart-parking-s3

# Create virtual environment (recommended)
python -m venv venv

# Activate (Linux/Mac)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install numpy pandas matplotlib rich
```

---

## 🚀 Quick Start

### Default configuration (500 spaces, 5 floors, 30 days)

```bash
python parking_simulator.py
```

**Expected output:**
```
University of Sharjah Smart Parking Simulator
  Strategies : S1 Traditional | S2 Minimalist | S3 Seuil Adaptatif 49%
  Duree      : 30 jours x 1440 min = 43,200 ticks
  Parking    : 500 places | 5 etages x 100 places | 5W/LED | 2,500W max
  Seuil S3   : 49 vehicules/etage (49%)

SIMULATION EN COURS
[████████████████████] 100.0% • 0:00:15

RESULTATS DE SIMULATION
┌─────────────────────────┬─────────────────┬────────────────┬─────────────────┐
│ Metrique                │ S1 Traditionnel │ S2 Minimaliste │ S3 Seuil Adapt. │
├─────────────────────────┼─────────────────┼────────────────┼─────────────────┤
│ Energie 30j (kWh)       │ 1,800.00        │ 1,605.98       │ 3.72            │
│ Projection annuelle     │ 21,900.0        │ 19,539.4       │ 45.2            │
│ CO2/an (kg)             │ 10,402.5        │ 9,281.2        │ 21.5            │
│ Cout/an ($)             │ $1,752.0        │ $1,563.2       │ $3.6            │
└─────────────────────────┴─────────────────┴────────────────┴─────────────────┘

Economies Energetiques
S3 vs S1: 99.8% reduction | 21,855 kWh/an | 10,381 kg CO2 evite
S3 vs S2: 99.8% reduction supplementaire
```

The random seed is hardcoded to **42**, so these figures are reproducible exactly.

---

## 📖 Command Reference

### 1. Baseline configuration (default)

```bash
python parking_simulator.py
```
- **Floors:** 5
- **Spots per floor:** 100
- **Total spaces:** 500
- **Threshold:** 49% (49 vehicles/floor)
- **Duration:** 30 days
- **Power per LED:** 5 W

---

### 2. Scalability test (2000 spaces)

```bash
python parking_simulator.py --floors 10 --spots 200
```
- **Floors:** 10
- **Spots per floor:** 200
- **Total spaces:** 2000
- **Threshold:** auto-scales to 98 (49% of 200)
- **Expected:** ≈100% savings, 8.5 kWh/year, LEDs off 99% of the time

The arrival rate is sized from total capacity, so Config. B receives four times the
traffic of Config. A. The further energy reduction is statistical: the relative
fluctuation of a Poisson-driven occupancy scales as 1/√S, so larger floors cross the
threshold less often (4.3% of ticks at 500 spaces against 0.7% at 2000).

---

### 3. Threshold sensitivity analysis

```bash
for t in 10 20 30 40 49 50 60 70 80 90; do
  python parking_simulator.py --floors 5 --spots 100 --threshold $t
done
```

**Measured results (500 spaces, 30 days, seed 42):**

| Threshold | 30-day energy | Savings | LEDs OFF | Drain active | Status |
|-----------|--------------|---------|----------|--------------|--------|
| 10% | 85.15 kWh | 95.3% | 51% | 49% | ✅ |
| 20% | 42.86 kWh | 97.6% | 68% | 32% | ✅ |
| 30% | 34.72 kWh | 98.1% | 71% | 29% | ✅ |
| 40% | 5.64 kWh | 99.7% | 95% | 5% | ✅ |
| **49%** | **3.72 kWh** | **99.8%** | **96%** | **4%** | **✅ retained** |
| 50% | 2.61 kWh | 99.9% | 97% | 3% | ✅ |
| ≥60% | 0.00 kWh | 100% | 100% | 0% | ⚠️ never binds |

**Why 49% and not 50%?** θ = 50% is marginally cheaper, but 49% is the largest value
*strictly* below one half — and it is that inequality (more than half of a floor still
free) that underpins the guidance requirement: below the threshold a driver finds a
space unaided, above it the search needs LED guidance. The choice maximises unlit
capacity for 1.1 kWh over the 30-day horizon.

**Why ≥60% is not usable.** With a peak occupancy of ~54%, a threshold of 60% or more
is never reached, so drainage never triggers and the grid stays permanently off. Energy
is nil, but floors are allowed past half capacity with no guidance at all — the service
requirement is violated. This is *not* a blocked facility: all vehicles are still
accommodated.

---

### 4. Short simulation (7 days)

```bash
python parking_simulator.py --days 7
```

---

### 5. Custom configuration

```bash
# Small parking (3 floors, 50 spots each)
python parking_simulator.py --floors 3 --spots 50 --days 7

# Large parking with custom threshold
python parking_simulator.py --floors 8 --spots 150 --threshold 60 --days 14

# High-power LEDs (10W instead of 5W)
python parking_simulator.py --power 10.0
```

---

## 🧪 Robustness Testing

The robustness study evaluates S3 across **25 traffic scenarios** combining arrival
intensity and mean parking duration. A dedicated script is provided — no source
editing is required.

```bash
# Full study (25 scenarios, 7 days each)
python robustness_test.py

# 9 key scenarios only
python robustness_test.py --quick

# 5 extreme scenarios only
python robustness_test.py --extreme

# Baseline scenario only
python robustness_test.py --baseline

# Custom horizon and configuration
python robustness_test.py --days 14 --floors 10 --spots 200 --output my_results
```

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--quick` | flag | — | Run 9 key scenarios only |
| `--extreme` | flag | — | Run 5 extreme scenarios only |
| `--baseline` | flag | — | Run the baseline scenario only |
| `--days` | int | 7 | Days per scenario |
| `--floors` | int | 5 | Number of floors |
| `--spots` | int | 100 | Spots per floor |
| `--output` | str | `robustness_results` | Output directory |

### 25-scenario matrix

| Arrival multiplier | Duration multipliers tested |
|-------------------|------------------------------|
| 0.5 | 0.5, 1.0, 1.5, 2.0 |
| 0.6, 0.7, 0.8, 0.9 | 1.0 |
| 1.0 | 0.5, 1.0, 1.5, 2.0 (**1.0 = baseline**) |
| 1.1, 1.2, 1.3, 1.4 | 1.0 |
| 1.5 | 0.5, 1.0, 1.5, 2.0 |
| 1.7 | 1.0 |
| 2.0 | 0.5, 1.0, 1.5, 2.0 |

The duration multiplier scales the mean parking session (4 h at ×1.0), so the tested
range spans 2 h to 8 h.

### Measured results

| Metric | Value |
|--------|-------|
| Scenarios tested | 25 |
| Mean savings | **99.67%** |
| Standard deviation | 0.34% |
| Minimum | 99.06% |
| Maximum | 100.00% |
| Scenarios above 99% | **25 / 25** |
| Scenarios at exactly 100% | 10 / 25 |
| Mean zero-power ratio | 91.8% |
| Mean drainage activity | 8.2% |

### Robustness output files

Written to `robustness_results/` (or `--output`):

| File | Description |
|------|-------------|
| `robustness_all_records.csv` | Hourly records for all 25 scenarios (raw data) |
| `robustness_summary.csv` | One row per scenario with aggregate metrics |
| `scenario_XX_*.csv` | Per-scenario hourly records |
| `robustness_report.png` | Six-panel synthesis figure |

---

## 📁 Output Files

After each simulation, the following files are generated in `simulation_results_{F}f_{S}p/`:

| File | Description | Format |
|------|-------------|--------|
| `hourly_data.csv` | Hourly metrics (power, occupancy, cumulative energy) | CSV |
| `daily_data.csv` | Daily aggregated metrics | CSV |
| `simulation_overview.png` | 30-day power, cumulative energy, daily energy, savings | PNG |
| `hourly_profile.png` | Average 24 h profile (power, occupancy, drain activity) | PNG |
| `annual_projections.png` | Annual energy, CO2, cost projections | PNG |
| `tableau_synthese.png` | Summary table with all metrics | PNG |

### CSV columns (hourly_data.csv)

| Column | Description | Unit |
|--------|-------------|------|
| `day` | Simulation day | integer |
| `hour` | Hour of day (0–23) | integer |
| `step` | Simulation tick (0–43199) | integer |
| `occ_s1` | S1 global occupancy | % |
| `occ_s2` | S2 global occupancy | % |
| `occ_s3` | S3 global occupancy | % |
| `power_s1` | S1 instantaneous power | W |
| `power_s2` | S2 instantaneous power | W |
| `power_s3` | S3 instantaneous power | W |
| `cum_kwh_s1` | S1 cumulative energy | kWh |
| `cum_kwh_s2` | S2 cumulative energy | kWh |
| `cum_kwh_s3` | S3 cumulative energy | kWh |
| `drain` | Current drainage floor (−1 if none) | integer |
| `blocked` | Number of blocked floors | integer |

---

## ⚙️ Configuration Parameters

### Command-line arguments

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--floors` | int | 5 | Number of parking floors |
| `--spots` | int | 100 | Parking spots per floor |
| `--threshold` | int | 49 | S3 threshold in vehicles (auto-scales to 49% if default) |
| `--days` | int | 30 | Simulation duration in days |
| `--power` | float | 5.0 | Power consumption per LED in Watts |

### Internal parameters (in source code)

| Parameter | Value | Description |
|-----------|-------|-------------|
| `CO2_FACTOR` | 0.475 | kg CO2 per kWh (UAE grid average) |
| `ENERGY_COST` | 0.08 | $/kWh electricity cost |
| `MINUTES_PER_DAY` | 1440 | Ticks per day |
| `STAY_DURATION` | N(240 min, 60 min) | Parking session duration |
| `Weekend reduction` | 65% | Traffic reduction on weekends |
| `Random seed` | 42 | Hardcoded, ensures reproducibility |

**On the arrival calibration.** The arrival rate is sized for a target load of 85% of
capacity per mean session (`_peak_arr = int(TOTAL_SPOTS * 0.85 / _dur_moy_h)`). Because
vehicles depart continuously, the resulting *standing* occupancy peaks at ≈54% around
10h–11h. The 85% figure is a sizing target, not a measured occupancy.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  Four-Layer IoT Architecture                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Layer 1: Sensing          Layer 2: Control                 │
│  ┌─────────────┐            ┌─────────────────────┐         │
│  │ IoT Sensors │            │ Physical Interface  │         │
│  │ 500 spots   │──MQTT────▶│ parking_reel_...    │         │
│  │ (free/occ)  │  publish   │ S1/S2/S3 strategies │         │
│  └─────────────┘            └─────────────────────┘         │
│         │                           │                       │
│         │                           │ MQTT publish          │
│         │                           ▼                       │
│         │                  ┌─────────────────────┐          │
│         │                  │   MQTT Broker       │          │
│         │                  │   Mosquitto v2.1.2  │          │
│         │                  │   TCP:1883 | WS:9001│          │
│         │                  └─────────────────────┘          │
│         │                           │                       │
│         │                           │ subscribe             │
│         │                           ▼                       │
│         │                  ┌─────────────────────┐          │
│         │                  │   Digital Twin      │          │
│         │                  │   jumeau_seuil_...  │          │
│         │                  │   Real-time monitor │          │
│         │                  └─────────────────────┘          │
│         │                                                   │
│         └──────────────────validates──────────────────────▶ │
│                             ┌─────────────────────┐         │
│                             │  Python Simulator   │         │
│                             │  parking_simulator  │         │
│                             │  43,200 ticks / 30d │         │
│                             └─────────────────────┘         │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📄 Reproducing the Paper

All tables and figures in the paper are produced from this repository:

```bash
# Table I  — Config. A (500 spaces)
python parking_simulator.py --floors 5 --spots 100

# Table II — Config. B (2000 spaces)
python parking_simulator.py --floors 10 --spots 200

# Table III — threshold sensitivity
for t in 10 20 30 40 49 50 60 70 80 90; do
  python parking_simulator.py --floors 5 --spots 100 --threshold $t
done

# Section V-I — robustness across 25 scenarios
python robustness_test.py
```

Figures in the paper are regenerated from the resulting CSVs:

```bash
python make_baseline_figs.py      # Fig. 2 to Fig. 5
python make_robustness_figs.py    # Fig. 6 and Fig. 7
```

---

## 📊 Interpreting Results

### Key metrics to monitor

1. **LEDs at 0 W (%):** higher is better. S3 should exceed 95% at 500 spaces.
2. **Drainage active (%):** lower is better. S3 should stay below 5%.
3. **Peak occupancy:** ≈54% at baseline traffic, just above the 49% threshold — this is
   what makes drainage trigger occasionally rather than constantly.
4. **Annual projection:** S3 should be below 100 kWh for 500 spaces.

### Validation checklist

- [ ] S1 power is constant at MAX_POWER (2500 W for 500 spaces)
- [ ] S2 power varies with occupancy, in the 1160–2500 W band
- [ ] S3 power is 0 W most of the time, with spikes ≤250 W
- [ ] S3 savings vs S1 ≥ 99.5%
- [ ] Weekend days show reduced S2 consumption; S3 unaffected
- [ ] Drainage activity is confined to the 10h–15h window

---

## 🐛 Troubleshooting

### "ModuleNotFoundError: No module named 'rich'"
```bash
pip install rich
```

### Matplotlib backend error
The simulator uses `matplotlib.use('Agg')` for headless environments. For interactive plots:
```python
# In parking_simulator.py:
# matplotlib.use('Agg')  # Headless
matplotlib.use('TkAgg')  # Interactive (requires GUI)
```

### Simulation too slow
- Reduce `--days` to 7 for quick tests
- The simulator processes ~3,000 ticks/second on modern CPUs

### Results differ from the paper
- The random seed is hardcoded to 42; do not change it
- Check that `--threshold` matches the configuration (49 for 100 spots per floor)
- Verify `--power` is 5.0 W per LED
- Each configuration writes to its own `simulation_results_{F}f_{S}p/` directory —
  make sure you are reading the right one

---

## 📚 Citation

If you use this simulator in your research, please cite:

```bibtex
@inproceedings{mahni2026smart,
  title     = {Energy-Efficient Smart Parking Management Using an Adaptive
               Threshold Strategy and IoT Digital Twin},
  author    = {Mahni, Djouher and Bounceur, Ahcene and Belkadi, Malika and
               Oulefki, Adel and Amira, Abbes},
  booktitle = {Proceedings of the IEEE International Conference},
  year      = {2026},
  note      = {Under review}
}
```

---

## 📧 Contact

- **Djouher Mahni** — djouher.mahni@ummto.dz
- **Ahcene Bounceur** — abounceur@sharjah.ac.ae
- **Project repository:** [https://github.com/djoumah/smart-parking]

---

## 📄 License

This project is released for academic and research purposes. Commercial use requires
explicit permission.

---

*Last updated: July 2026*
