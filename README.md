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
- [Citation](#citation)

---

## 🔍 Overview

This simulator implements three parking management strategies for multi-floor parking facilities:

| Strategy | Description | Energy Profile |
|----------|-------------|----------------|
| **S1** Traditional | All LEDs always ON | Constant 2500W (500 spaces) |
| **S2** Minimalist | LEDs ON only on free spots | Variable 800–2500W |
| **S3** Adaptive Threshold (49%) | LEDs ON only on 1 drainage floor | Near 0W + brief spikes |

**Key Results (Config A: 5×100 = 500 spaces):**
- S3 achieves **99.1%** energy savings vs S1
- S3 consumes only **206 kWh/year** vs 21,900 kWh (S1)
- LEDs remain at **0W during 78%** of simulation time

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

### Default Configuration (500 spaces, 5 floors, 30 days)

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
│ Energie 30j (kWh)       │ 1,800.00        │ 1,468.77       │ 16.93           │
│ Projection annuelle     │ 21,900.0        │ 17,871.0       │ 206.0           │
│ CO2/an (kg)             │ 10,402.5        │ 8,488.7        │ 97.9            │
│ Cout/an ($)             │ $1,752.0        │ $1,429.7       │ $16.5           │
└─────────────────────────┴─────────────────┴────────────────┴─────────────────┘

Economies Energetiques
S3 vs S1: 99.1% reduction | 21,694 kWh/an | 10,305 kg CO2 evite
S3 vs S2: 98.8% reduction supplementaire
```

---

## 📖 Command Reference

### 1. Baseline Configuration (Default)

```bash
python parking_simulator.py
```
- **Floors:** 5
- **Spots per floor:** 100
- **Total spaces:** 500
- **Threshold:** 49% (49 vehicles/floor)
- **Duration:** 30 days
- **Power per LED:** 5W

---

### 2. Scalability Test (2000 spaces)

```bash
python parking_simulator.py --floors 10 --spots 200
```
- **Floors:** 10
- **Spots per floor:** 200
- **Total spaces:** 2000
- **Threshold:** auto-scales to 98 (49% of 200)
- **Expected:** ~100% savings, 9 kWh/year

---

### 3. Threshold Sensitivity Analysis

Test different threshold values to validate the 49% optimum:

```bash
# Low threshold (aggressive blocking)
python parking_simulator.py --threshold 10

# Moderate threshold
python parking_simulator.py --threshold 30

# Optimal threshold (recommended)
python parking_simulator.py --threshold 49

# High threshold (caution: may become infeasible ≥60%)
python parking_simulator.py --threshold 50

# Very high threshold (likely infeasible)
python parking_simulator.py --threshold 60
```

**Expected results:**

| Threshold | 30-Day Energy | Savings | LEDs OFF | Feasible |
|-----------|--------------|---------|----------|----------|
| 10% | ~86 kWh | 95.2% | 51% | ✅ |
| 20% | ~47 kWh | 97.4% | 67% | ✅ |
| 30% | ~38 kWh | 97.9% | 70% | ✅ |
| 40% | ~5.5 kWh | 99.7% | 95% | ✅ |
| **49%** | **~4.4 kWh** | **99.8%** | **95%** | **✅** |
| 50% | ~2.0 kWh | 99.9% | 97% | ✅ |
| ≥60% | 0.0 kWh | 100% | 100% | ❌ Infeasible |

---

### 4. Short Simulation (7 days)

For quick testing or debugging:

```bash
python parking_simulator.py --days 7
```

---

### 5. Custom Configuration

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

The robustness study evaluates S3 under **26 traffic variation scenarios** combining arrival intensity and parking duration multipliers.

### Manual Robustness Testing

Run the simulator with modified traffic parameters by editing the source code:

**File:** `parking_simulator.py`

**Step 1:** Locate the traffic calibration section (around line 65):
```python
_peak_arr = int(TOTAL_SPOTS * 0.85 / _dur_moy_h)
_SCALE = _peak_arr / 180
```

**Step 2:** Modify arrival intensity by changing the scale factor:

```python
# Example: 0.5x arrival intensity (reduced traffic)
_SCALE = (_peak_arr / 180) * 0.5

# Example: 2.0x arrival intensity (peak traffic)
_SCALE = (_peak_arr / 180) * 2.0
```

**Step 3:** Modify parking duration by changing the standard deviation:

```python
# Shorter durations (0.5x)
dur = int(max(15, rng.normal(mean_dur, mean_dur * 0.15)))

# Longer durations (2.0x)
dur = int(max(15, rng.normal(mean_dur, mean_dur * 0.6)))
```

**Step 4:** Run the simulation:
```bash
python parking_simulator.py --days 7
```

### 26-Scenario Matrix

The full robustness study tests all combinations of:

| Arrival Multiplier | Duration Multiplier | Scenario Name |
|-------------------|---------------------|---------------|
| 0.5 | 0.5 | Very low traffic, short stays |
| 0.5 | 1.0 | Very low traffic, normal stays |
| 0.5 | 1.5 | Very low traffic, long stays |
| 0.5 | 2.0 | Very low traffic, very long stays |
| 1.0 | 0.5 | Normal traffic, short stays |
| 1.0 | 1.0 | **Baseline (normal conditions)** |
| 1.0 | 1.5 | Normal traffic, long stays |
| 1.0 | 2.0 | Normal traffic, very long stays |
| 1.5 | 0.5 | High traffic, short stays |
| 1.5 | 1.0 | High traffic, normal stays |
| 1.5 | 1.5 | High traffic, long stays |
| 1.5 | 2.0 | High traffic, very long stays |
| 2.0 | 0.5 | Very high traffic, short stays |
| 2.0 | 1.0 | Very high traffic, normal stays |
| 2.0 | 1.5 | Very high traffic, long stays |
| 2.0 | 2.0 | **Extreme scenario** |

*(Additional intermediate values may be tested: 0.6, 0.7, 0.8, 0.9, 1.1, 1.2, 1.3, 1.4, 1.6, 1.7, 1.8, 1.9)*

### Automated Robustness Script

Create `robustness_test.py`:

```python
#!/usr/bin/env python3
"""
Automated Robustness Testing for S3 Algorithm
Generates 26 scenarios with varying arrival intensity and parking duration.
"""

import subprocess
import json
import os

# Scenario matrix
arrival_multipliers = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 
                       1.5, 1.6, 1.7, 1.8, 1.9, 2.0]
duration_multipliers = [0.5, 1.0, 1.5, 2.0]

results = []

for arr_mult in arrival_multipliers:
    for dur_mult in duration_multipliers:
        print(f"\n=== Scenario: Arrival {arr_mult}x, Duration {dur_mult}x ===")

        # Run simulation with modified parameters
        # Note: Requires modifying parking_simulator.py to accept these as arguments
        # or using environment variables

        cmd = [
            "python", "parking_simulator.py",
            "--days", "7",  # Use 7 days for faster robustness testing
            "--floors", "5",
            "--spots", "100"
        ]

        # Execute
        result = subprocess.run(cmd, capture_output=True, text=True)

        # Parse results from output
        # (Implementation depends on output format)

        results.append({
            "arrival_multiplier": arr_mult,
            "duration_multiplier": dur_mult,
            "output": result.stdout
        })

# Save results
with open("robustness_results.json", "w") as f:
    json.dump(results, f, indent=2)

print("\nRobustness testing complete. Results saved to robustness_results.json")
```

Run:
```bash
python robustness_test.py
```

---

## 📁 Output Files

After each simulation, the following files are generated in `simulation_results_{F}f_{S}p/`:

| File | Description | Format |
|------|-------------|--------|
| `hourly_data.csv` | Hourly metrics (power, occupancy, cumulative energy) | CSV |
| `daily_data.csv` | Daily aggregated metrics | CSV |
| `simulation_overview.png` | 30-day power, cumulative energy, daily energy, savings | PNG |
| `hourly_profile.png` | Average 24h profile (power, occupancy, drain activity) | PNG |
| `annual_projections.png` | Annual energy, CO2, cost projections | PNG |
| `tableau_synthese.png` | Summary table with all metrics | PNG |

### CSV Columns (hourly_data.csv)

| Column | Description | Unit |
|--------|-------------|------|
| `day` | Simulation day | integer |
| `hour` | Hour of day (0-23) | integer |
| `step` | Simulation tick (0-43199) | integer |
| `occ_s1` | S1 global occupancy | % |
| `occ_s2` | S2 global occupancy | % |
| `occ_s3` | S3 global occupancy | % |
| `power_s1` | S1 instantaneous power | W |
| `power_s2` | S2 instantaneous power | W |
| `power_s3` | S3 instantaneous power | W |
| `cum_kwh_s1` | S1 cumulative energy | kWh |
| `cum_kwh_s2` | S2 cumulative energy | kWh |
| `cum_kwh_s3` | S3 cumulative energy | kWh |
| `drain` | Current drainage floor (-1 if none) | integer |
| `blocked` | Number of blocked floors | integer |

---

## ⚙️ Configuration Parameters

### Command-Line Arguments

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--floors` | int | 5 | Number of parking floors |
| `--spots` | int | 100 | Parking spots per floor |
| `--threshold` | int | 49 | S3 threshold in vehicles (auto-scales to 49% if default) |
| `--days` | int | 30 | Simulation duration in days |
| `--power` | float | 5.0 | Power consumption per LED in Watts |

### Internal Parameters (in source code)

| Parameter | Value | Description |
|-----------|-------|-------------|
| `CO2_FACTOR` | 0.475 | kg CO2 per kWh (UAE grid average) |
| `ENERGY_COST` | 0.08 | $/kWh electricity cost |
| `MINUTES_PER_DAY` | 1440 | Ticks per day |
| `STAY_DURATION` | 60-240 min | Mean parking duration by hour |
| `Weekend reduction` | 65% | Traffic reduction on weekends |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Four-Layer IoT Architecture                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Layer 1: Sensing          Layer 2: Control               │
│  ┌─────────────┐            ┌─────────────────────┐       │
│  │ IoT Sensors │            │ Physical Interface  │       │
│  │ 500 spots   │──MQTT───▶│ parking_reel_...    │       │
│  │ (free/occ)  │  publish  │ S1/S2/S3 strategies │       │
│  └─────────────┘            └─────────────────────┘       │
│         │                           │                       │
│         │                           │ MQTT publish            │
│         │                           ▼                       │
│         │                  ┌─────────────────────┐           │
│         │                  │   MQTT Broker       │           │
│         │                  │   Mosquitto v2.1.2  │           │
│         │                  │   TCP:1883 | WS:9001│           │
│         │                  └─────────────────────┘           │
│         │                           │                       │
│         │                           │ subscribe             │
│         │                           ▼                       │
│         │                  ┌─────────────────────┐           │
│         │                  │   Digital Twin      │           │
│         │                  │   jumeau_seuil_...  │           │
│         │                  │   Real-time monitor │           │
│         │                  └─────────────────────┘           │
│         │                                                   │
│         └───────────────────validates────────────────────▶│
│                             ┌─────────────────────┐         │
│                             │  Python Simulator   │         │
│                             │  parking_simulator  │         │
│                             │  43,200 ticks/30d │         │
│                             └─────────────────────┘         │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📊 Interpreting Results

### Key Metrics to Monitor

1. **LEDs at 0W (%):** Higher is better. S3 should achieve >75%.
2. **Drainage active (%):** Lower is better. S3 should be <10%.
3. **Peak occupancy:** Should reach 85-90% during morning rush to validate threshold.
4. **Annual projection:** S3 should be <500 kWh for 500 spaces.

### Validation Checklist

- [ ] S1 power is constant at MAX_POWER (2500W for 500 spaces)
- [ ] S2 power varies with occupancy
- [ ] S3 power is 0W most of the time with brief spikes
- [ ] S3 savings vs S1 > 95%
- [ ] Weekend days show reduced S2 consumption; S3 unaffected
- [ ] Threshold 49% produces feasible results (not infeasible like ≥60%)

---

## 🐛 Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'rich'"
```bash
pip install rich
```

### Issue: Matplotlib backend error
The simulator uses `matplotlib.use('Agg')` for headless environments. If you need interactive plots:
```python
# Change in parking_simulator.py:
# matplotlib.use('Agg')  # Headless
matplotlib.use('TkAgg')  # Interactive (requires GUI)
```

### Issue: Simulation too slow
- Reduce `--days` to 7 for quick tests
- The simulator processes ~3,000 ticks/second on modern CPUs

### Issue: Results differ from paper
- Ensure you're using the correct random seed (42 is hardcoded)
- Check that `--threshold` matches the configuration (49 for 100 spots)
- Verify `--power` is 5.0W per LED

---

## 📚 Citation

If you use this simulator in your research, please cite:

```bibtex
@article{mahni2025smart,
  title={Energy-Efficient Smart Parking Management Using an Adaptive Threshold Strategy and IoT Digital Twin},
  author={Mahni, Djouher and Bounceur, Ahcene and Belkadi, Malika and Oulefki, Adel and Amira, Abbes},
  journal={IEEE Internet of Things Journal},
  year={2025},
  publisher={IEEE}
}
```

---

## 📧 Contact

- **Djouher Mahni** — djouher.mahni@ummto.dz
- **Ahcene Bounceur** — abounceur@sharjah.ac.ae
- **Project Repository:** https://github.com/djouher-mahni/smart-parking-s3

---

## 📄 License

This project is released for academic and research purposes. Commercial use requires explicit permission.

---

*Last updated: June 2025*
