# Project Context — CAOA JSSP Engine

Dokumen ini merangkum keseluruhan deskripsi teknikal repository `caoa_jssp_engine` secara sistematis, dari proses awal (data preprocessing) hingga akhir (output artefak dan eksperimen statistik).

---

## 1. Gambaran Umum

Repository ini menyelesaikan **Job Shop Scheduling Problem (JSSP)** untuk domain penjadwalan voyage kapal di logistik maritim. Setiap voyage memiliki serangkaian operasi berurutan yang harus dijadwalkan pada machine (pelabuhan) tertentu, dengan mematuhi:

- Urutan operasi dalam voyage (precedence constraint)
- Waktu kedatangan awal (`A_lj`) per operasi
- Sailing time (`TSail_lj`) antar operasi
- Kapasitas berth per machine (`num_berth`)
- Constraint pasang surut (tidal) sebagai hard constraint
- Target waktu selesai voyage (`\tau_j`)

**Objective utama**: minimasi `total_tardiness` — jumlah keterlambatan semua voyage terhadap due time masing-masing.

```
total_tardiness = Σ max(0, C_j − d_j)
d_j = first_arrival_j + \tau_j
```

---

## 2. Struktur Direktori

```
caoa_jssp_engine/
├── data/
│   ├── raw/                          # Data mentah (voyage_data.csv, tidal_data.csv, tidal_rules.csv)
│   ├── processed/                    # Data siap pakai (hasil preprocessing)
│   └── results/                      # Output hasil eksperimen
│       ├── caoa/
│       ├── caoassr/
│       ├── gwo/
│       └── nonparametric/
├── preprocessing/                    # Pipeline transformasi data
│   ├── data_transformer.py           # Konversi raw → JSSP format
│   ├── data_slicer_default.py        # Slicing per wilayah & layer
│   ├── data_slicer_layer.py          # Varian slicer alternatif
│   ├── data_slicer_stress.py         # Varian slicer stress test
│   └── prepare_tidal.py             # Komputasi tidal windows
├── engine/                           # Core engine
│   ├── decoder_insertion.py          # Decoder: vektor prioritas → schedule
│   ├── fcfs.py                       # Baseline FCFS event-driven
│   ├── tidal_checker.py             # Pengecekan constraint pasang surut
│   ├── metrics.py                    # Perhitungan tardiness & feasibility
│   ├── caoa.py                       # Optimizer CAOA
│   ├── caoassr.py                   # Optimizer CAOA + SSR/RDK guidance
│   └── gwo.py                       # Optimizer Grey Wolf (pembanding)
├── utils/                            # Utilitas pendukung
│   ├── data_loader.py               # Loader data runtime
│   ├── compare_fcfs_caoa.py         # Perbandingan FCFS vs optimizer
│   ├── detect_late_voyage.py        # Deteksi voyage terlambat
│   ├── detect_overlap.py            # Deteksi overlap schedule
│   ├── plot_convergence.py          # Plot kurva konvergensi
│   ├── plot_voyage_infographic.py   # Infografis voyage
│   └── tune_caoa.py                 # Hyperparameter tuning via Optuna
├── experiments/                      # Eksperimen statistik
│   ├── caoa_vs_ssr.py               # 30-run CAOA vs CAOASSR
│   ├── test_nonparametric.py        # Uji nonparametrik lengkap (3 algoritma)
│   ├── run_compare.py               # Runner perbandingan
│   └── notebook.ipynb               # Notebook analisis
├── run_insertion_caoa.py             # Entry point CAOA
├── run_insertion_caoassr.py          # Entry point CAOASSR
└── run_insertion_gwo.py              # Entry point GWO
```

### 2.1 Ringkasan Dataset Aktual

Ringkasan ini penting untuk penulisan proposal dan buku skripsi karena menjelaskan skala kasus uji yang benar-benar dipakai oleh engine, bukan hanya rancangan konseptualnya.

| Artefak | Ukuran | Keterangan |
|---------|-------:|------------|
| `data/processed/jssp_data.csv` | 8542 operasi | Dataset operasi penuh hasil transformasi raw voyage |
| `data/processed/job_target_time.csv` | 583 voyage target | Target waktu per pasangan `(job_id, voyage)` |
| `data/processed/machine_master.csv` | 82 machine | Daftar pelabuhan/machine logis dan kapasitas berth |
| `data/processed/jssp_data_sliced.csv` | 889 operasi | Dataset eksperimen utama setelah slicing wilayah/layer |
| `data/processed/job_target_time_sliced.csv` | 69 voyage target | Target waktu untuk dataset sliced |
| `data/processed/tidal_constraints.csv` | 28 aturan | Aturan tidal untuk 16 machine yang memiliki constraint |
| `data/processed/tidal_feasible_windows.csv` | 6330 window | Window pasang surut feasible hasil preprocessing |
| `data/processed/tidal_hourly_lookup.csv` | 140160 baris | Lookup elevasi pasang surut per jam |

Distribusi operasi pada dataset penuh berdasarkan `wilayah_kapal`:

| Wilayah | Jumlah Operasi |
|---------|---------------:|
| Timur | 3931 |
| Tengah | 3410 |
| Barat | 1201 |

Dataset eksperimen default memakai wilayah `Timur` dengan `max_layers=10`. Setelah slicing, jumlah operasi menjadi 889, dengan 25 `job_id`, 69 pasangan voyage, dan 77 machine yang muncul di data operasi.

### 2.2 Data Dictionary Utama

#### `jssp_data.csv` / `jssp_data_sliced.csv`

| Kolom | Makna |
|-------|-------|
| `job_id` | ID numerik kapal. Pada data sliced, ID ini diremap agar berurutan mulai dari 0 |
| `voyage` | Nomor voyage yang diekstrak dari kolom raw `VOYAGE` |
| `machine_id` | ID machine/pelabuhan logis tempat operasi diproses |
| `op_seq` | Urutan operasi dalam satu pasangan `(job_id, voyage)` |
| `rute` | Label rute (`default`, `A`, atau `B`) berdasarkan aturan trayek kapal |
| `layer_id` | Layer hasil Layer Detection Rule untuk menangani kunjungan berulang ke machine |
| `A_lj` | Arrival/release time operasi dalam satuan jam relatif dari `T_ZERO` |
| `p_lj` | Durasi proses/sandar operasi dalam jam |
| `TSail_lj` | Sailing time setelah operasi selesai menuju operasi berikutnya |
| `wilayah_kapal` | Wilayah dominan kapal. Kolom ini ada pada dataset penuh dan dihapus pada dataset sliced |
| `ship_name` | Nama kapal, dipakai antara lain untuk pencocokan tidal constraint |

#### `machine_master.csv`

| Kolom | Makna |
|-------|-------|
| `PELABUHAN_LOGIS` | Nama pelabuhan logis. Pelabuhan dengan durasi sandar panjang dapat diberi prefix `D_` |
| `machine_id` | ID numerik machine |
| `num_berth` | Kapasitas paralel operasi pada machine tersebut |

Catatan penting: pada file saat ini, nilai `num_berth` aktual bernilai 1 untuk semua machine. Dengan demikian, model eksperimen yang berjalan saat ini merepresentasikan setiap machine sebagai satu berth aktif, walaupun struktur engine sudah mendukung kapasitas lebih dari satu.

#### `job_target_time.csv` / `job_target_time_sliced.csv`

| Kolom | Makna |
|-------|-------|
| `job_id` | ID kapal |
| `voyage` | Nomor voyage |
| `ship_name` | Nama kapal |
| `\tau_j` | Target durasi penyelesaian voyage dalam jam, relatif dari arrival pertama voyage |

#### `tidal_constraints.csv`

| Kolom | Makna |
|-------|-------|
| `machine_id` | Machine/pelabuhan yang terkena constraint pasang surut |
| `port_name` | Nama pelabuhan pada data tidal |
| `E_min` | Elevasi minimum agar kondisi dianggap feasible |
| `buffer_time` | Buffer waktu untuk mode `alur` |
| `ship_name` | Kapal yang terkena aturan tersebut |
| `mode` | Jenis constraint: `alur` atau `sandar` |

---

## 3. Pipeline Data (Preprocessing)

### 3.1 Data Transformer (`preprocessing/data_transformer.py`)

Mengubah data mentah `data/raw/voyage_data.csv` menjadi format JSSP:

1. **Parsing waktu**: Konversi kolom `ETA_TANGGAL`, `ETA_JAM`, `ETD_TANGGAL`, `ETD_JAM` menjadi timestamp. Menangani format bulan Indonesia (Mei→May, Agu→Aug, dll).
2. **Hour offset**: Semua waktu dikonversi ke satuan jam relatif dari epoch `T_ZERO = 2025-01-01 00:00:00`.
   - `A_lj = (ETA − T_ZERO) / 3600` (arrival time)
   - `p_lj = ETD − ETA` (processing duration)
3. **Sailing time**: `TSail_lj = A_lj(next_op) − ETD(current_op)` per kapal.
4. **Machine mapping**: Pelabuhan dipetakan ke `machine_id`. Pelabuhan dengan durasi sandar > 90 jam diberi prefix `D_` (pelabuhan logis terpisah).
5. **Job mapping**: Setiap kapal unik → satu `job_id`.
6. **Voyage**: Diambil dari kolom `VOYAGE` (bagian integer).
7. **Route rules**: Kapal-kapal tertentu memiliki rute spesifik (A/B) berdasarkan apakah voyage melewati pelabuhan tertentu.
8. **Layer Detection Rule (LDR)**: Mendeteksi pengulangan kunjungan machine untuk membagi operasi ke dalam layer.
9. **Region mapping**: Setiap pelabuhan dikelompokkan ke wilayah (Barat, Tengah, Timur).
10. **Target time (`\tau_j`)**: Dihitung berdasarkan `SK_Trayek` — durasi waktu target per kapal per rute.

**Output**:
- `data/processed/jssp_data.csv` — data operasi lengkap
- `data/processed/machine_master.csv` — daftar machine + kapasitas berth
- `data/processed/job_target_time.csv` — target waktu per voyage

### 3.2 Data Slicer (`preprocessing/data_slicer_default.py`)

Memfilter data untuk eksperimen:
- Memilih wilayah tertentu (default: `Timur`)
- Membatasi jumlah layer (default: `max_layers=10`)
- Melakukan remapping `job_id` agar berurutan dari 0
- Menghitung ulang `op_seq` per `(job_id, voyage)`

**Output**:
- `data/processed/jssp_data_sliced.csv`
- `data/processed/job_target_time_sliced.csv`

### 3.3 Tidal Preprocessing (`preprocessing/prepare_tidal.py`)

Memproses data pasang surut menjadi feasible windows:

1. **Load rules**: `data/raw/tidal_rules.csv` berisi konfigurasi per pelabuhan: `port_name`, `E_min` (elevasi minimum), `buffer_time`, `ship_name`, `mode`.
2. **Join** rules dengan `machine_master` untuk mendapatkan `machine_id`.
3. **Load tidal data**: `data/raw/tidal_data.csv` (~148K baris) berisi elevasi pasang surut per jam.
4. **Hitung feasibility**: Jam dianggap feasible jika `tidal_elevation >= E_min`.
5. **Extract contiguous windows**: Jam-jam feasible berurutan digabung menjadi window `[start, end]`.
6. **Mode `alur`**: Arrival window = `[raw_start + buffer, raw_end]`, departure window = `[raw_start, raw_end − buffer]`.
7. **Mode `sandar`**: Raw window disimpan apa adanya; pengecekan dilakukan via overlap.

**Output**:
- `data/processed/tidal_constraints.csv` — konfigurasi constraint per machine
- `data/processed/tidal_feasible_windows.csv` — window feasible per machine
- `data/processed/tidal_hourly_lookup.csv` — lookup elevasi per jam (~5MB)

---

## 4. Data Loader Runtime (`utils/data_loader.py`)

Fungsi `load_real_jssp_data(data_dir)` memuat tiga file sliced:
- `jssp_data_sliced.csv` → `df_ops`
- `machine_master.csv` → `df_machine`
- `job_target_time_sliced.csv` → `df_target`

Validasi kritis: pasangan `(job_id, voyage)` di data operasi dan target harus **identik**. Jika ada mismatch, runtime langsung error.

---

## 5. Core Engine

### 5.1 Decoder (`engine/decoder_insertion.py`)

**Kelas `ActiveScheduleDecoder`** — komponen sentral yang mengubah vektor prioritas kontinu menjadi schedule valid.

**Inisialisasi**:
- Membaca data operasi, machine capacity, tidal checker, dan target waktu
- Membangun `L_ref`: daftar referensi operasi `(job_id, voyage, op_seq)` yang menentukan mapping indeks vektor ke operasi

**Method `decode_from_continuous(X)`**:

Input: vektor `X ∈ [0,1]^n` di mana `n = jumlah_operasi`. Setiap `X[i]` adalah prioritas operasi ke-i di `L_ref`. Nilai lebih kecil = prioritas lebih tinggi.

Algoritma decoding (greedy priority-based):
1. Inisialisasi: semua voyage mulai dari operasi pertama
2. **Loop** selama masih ada operasi belum dijadwalkan:
   - Kumpulkan operasi **eligible**: hanya operasi berikutnya dari setiap voyage yang precedence-nya terpenuhi
   - Hitung **release time**: operasi pertama = `A_lj`, selanjutnya = `C_lj(prev) + TSail_lj(prev)`
   - Pilih operasi eligible dengan **prioritas terkecil** (tie-break: arrival, job_id, voyage, op_seq)
   - Cari **earliest feasible slot** pada machine target:
     - Pertama tanpa tidal → `capacity_ready`
     - Kedua dengan tidal → `start_h`
   - Cek **kapasitas**: overlap counting terhadap `num_berth`
   - Jika `start_h = inf` → schedule infeasible
   - Catat operasi: `S_lj`, `C_lj`, `congestion_wait`, `tidal_wait`
3. Hitung metrics dari schedule yang dihasilkan

**Method `fitness(X)`**: shortcut yang mengembalikan `total_tardiness` dari decode.

**Capacity checking** (`_has_capacity_for_interval`):
- Menggunakan event-based overlap counting
- Menghitung jumlah operasi yang overlap pada interval `[start, end]`
- Feasible jika overlap < capacity

### 5.2 FCFS Baseline (`engine/fcfs.py`)

**Event-driven First Come First Served** scheduler:

1. Inisialisasi event queue (min-heap) dengan arrival pertama setiap voyage
2. Dua tipe event:
   - `ev_type=0` (kedatangan): cek kapasitas → jika ada berth, jadwalkan langsung (dengan tidal check); jika penuh, masuk antrian
   - `ev_type=1` (selesai sandar): lepas berth, dorong operasi berikutnya ke event queue, proses antrian machine jika ada
3. Tidal check diterapkan sebelum penjadwalan
4. Menghasilkan `schedule_df` dan `metrics` yang sama formatnya dengan decoder

### 5.3 Tidal Checker (`engine/tidal_checker.py`)

**Kelas `TidalChecker`** — mengelola hard constraint pasang surut.

**Dua mode operasi**:

| Aspek | Mode `alur` | Mode `sandar` |
|-------|-------------|---------------|
| Konteks | Kapal masuk/keluar alur pelabuhan | Kapal saat sandar di pelabuhan |
| Constraint | `start_h ∈ arrival_window` DAN `end_h ∈ departure_window` | `[start_h, end_h]` overlap dengan ≥1 raw feasible window |
| Arrival/Departure | Menggunakan buffered windows | Tidak dipakai (NaN) |

**API utama**:
- `has_tidal_constraint(machine_id, ship_name)` → apakah machine+kapal punya constraint
- `is_feasible(machine_id, start_h, duration_h, ship_name)` → cek feasibility
- `find_next_start(machine_id, earliest_h, duration_h, ship_name)` → cari start feasible terdekat
- `delay_hours(...)` → hitung delay akibat tidal

**Optimasi**: Binary search pada sorted window arrays untuk pencarian O(log n).

### 5.4 Metrics (`engine/metrics.py`)

Dua fungsi utama:

- `compute_schedule_metrics(schedule_df, job_target)`:
  - Per voyage: `due = first_arrival + \tau_j`, `tardiness = max(0, last_completion − due)`
  - Aggregat: `total_tardiness`, `max_tardiness`, `late_voyage_count`
  - `is_feasible = True` jika semua constraint terpenuhi

- `build_infeasible_metrics(reason)`:
  - Mengembalikan metrics dengan penalty `1e12` untuk schedule infeasible

---

## 6. Algoritma Optimasi

Semua optimizer bekerja pada **representasi yang sama**: vektor kontinu `X ∈ [0,1]^dim` di mana `dim = jumlah operasi`. Decoder mengubah vektor ini menjadi schedule.

### 6.1 CAOA (`engine/caoa.py`)

**Crocodile Ambush Optimization Algorithm** — metaheuristik terinspirasi perilaku buaya.

Parameter: `N` (populasi), `max_iter`, `alpha`, `beta`, `gamma`, `delta`, `initial_energy`.

**Mekanisme per iterasi**:
1. **Seleksi pemimpin** (Pers. 6): probabilitas proporsional terhadap `1/(1 + f_shifted)`, shifted fitness
2. **Pergerakan berburu** (Pers. 9): `new_pos = pos[i] + α(leader − pos[i]) + β(1 − 2r)`
3. **Deteksi deteriorasi** (Pers. 7-8): jika `|new_fit − old_fit| > δ` dan `new_fit > old_fit` → reinisialisasi acak
4. **Peluruhan energi** (Pers. 4-5): `energy -= γ × ‖displacement‖`
5. **Pemulihan energi**: jika `energy ≤ 0` → reinisialisasi posisi + reset energi
6. **Update global best** (Pers. 12)

**Output**: `(gBestScore, gBest, cg_curve, avg_curve)`

### 6.2 CAOASSR (`engine/caoassr.py`)

**CAOA + Search Space Reduction / Random-key Directed Knowledge** — varian CAOA yang paling canggih (~957 baris).

**Ekstensi utama di atas CAOA standar**:

1. **Elite Archive**: Menyimpan `elite_size` solusi terbaik berdasarkan machine-order signature (bukan hanya fitness). Diupdate setiap `IT` iterasi.

2. **Diversity Metrics** (dihitung setiap `IT` iterasi):
   - `unique_ranking_count`: jumlah urutan prioritas unik
   - `unique_schedule_count`: jumlah schedule unik (decoded signature)
   - `unique_machine_family_count`: jumlah machine-order family unik
   - `avg_pairwise_machine_order_distance`: jarak rata-rata antar solusi
   - `avg_pairwise_ranking_distance`: Kendall tau distance rata-rata
   - `dup_ratio_to_gbest`: rasio duplikat terhadap global best

3. **Priority Knowledge Building** (`_build_operation_priority_knowledge_from_archive`):
   - Mengekstrak prioritas operasi dari elite archive
   - Menghitung weighted mean dan confidence per operasi
   - Weight berdasarkan fitness gap terhadap best

4. **Dimensional Search Guidance (SSR/DEx)** (`_build_dimensional_search_guidance`):
   - Menghitung korelasi per dimensi antara posisi dan fitness
   - Membangun `reduced_lb/ub` berdasarkan elite range + directional anchor
   - `confidence` per dimensi = 0.5×|correlation| + 0.5×convergence_strength

5. **Inline Guidance** (`_apply_inline_search_guidance`):
   - Dengan probabilitas `ssr_inline_prob`, modifikasi kandidat:
     - Dimensi high-confidence: blend ke reduced range
     - Dimensi low-confidence: eksplorasi (uniform random atau opposition-based)

6. **Knowledge-guided Reinitialisation**:
   - Saat deterioration atau energy depletion, reinisialisasi menggunakan priority knowledge (bukan pure random)
   - Menghasilkan posisi berdasarkan noisy ranked priority scores

**Diagnostic output**: RDK logs per iterasi mencatat semua metriks diversitas, guidance activity, dan knowledge status.

### 6.3 GWO (`engine/gwo.py`)

**Grey Wolf Optimizer** — metaheuristik berbasis hierarki serigala (Alpha, Beta, Delta).

1. Evaluasi fitness → update hierarki Alpha/Beta/Delta
2. Parameter `a` menurun linear dari 2 ke 0
3. Update posisi: rata-rata tarikan dari Alpha, Beta, Delta
4. Posisi dibatasi dalam `[lb, ub]`

**Output**: `(gBestScore, gBest, cg_curve)`

---

## 7. Entry Points (Runners)

### 7.1 Alur Eksekusi Umum

Ketiga runner (`run_insertion_caoa.py`, `run_insertion_caoassr.py`, `run_insertion_gwo.py`) mengikuti pola yang sama:

```
1. Set seed → np.random.seed(42)
2. Load data → load_real_jssp_data()
3. Init TidalChecker
4. Run FCFS baseline → schedule + metrics
5. ensure_feasible(fcfs_metrics)
6. Init decoder (ActiveScheduleDecoder)
7. Run optimizer (CAOA / CAOASSR / GWO)
8. Decode best_position → schedule + metrics
9. ensure_feasible(optimizer_metrics)
10. Save semua artefak
11. Print perbandingan FCFS vs optimizer
```

### 7.2 Parameter Default

| Parameter | CAOA | CAOASSR | GWO |
|-----------|------|---------|-----|
| N / pop_size | 10 | 10 | 10 |
| max_iter | 100 | 100 | 100 |
| lb / ub | 0.0 / 1.0 | 0.0 / 1.0 | 0.0 / 1.0 |
| alpha | 0.79 | 0.79 | — |
| beta | 0.08 | 0.08 | — |
| gamma | 0.05 | 0.05 | — |
| delta | 19.48 | 19.48 | — |
| initial_energy | 10 | 10 | — |
| IT (SSR period) | — | 10 | — |
| elite_size | — | 5 | — |

### 7.3 Feasibility Guard

Semua runner memanggil `ensure_feasible()` setelah FCFS dan setelah optimizer. Jika schedule infeasible, runner **raise RuntimeError** dan berhenti — mencegah penyimpanan schedule invalid.

---

## 8. Output Artefak

Setiap runner menghasilkan file berikut ke `data/results/<algorithm>/`:

| File | Deskripsi |
|------|-----------|
| `<alg>_optimized_timetable.csv` | Schedule operasi: S_lj, C_lj, machine, delays |
| `<alg>_optimized_metrics.json` | total_tardiness, max_tardiness, late_count, feasibility |
| `<alg>_best_position.npy` | Vektor prioritas terbaik |
| `<alg>_convergence_curve.npy/.json` | Perkembangan objective per iterasi |
| `<alg>_voyage_debug_report.csv` | Detail tardiness per voyage |
| `<alg>_voyage_debug_summary.json` | Statistik ringkas voyage |
| `fcfs_baseline_timetable.csv` | Schedule FCFS |
| `fcfs_baseline_metrics.json` | Metrics FCFS |
| `fcfs_vs_<alg>_voyage_comparison.csv` | Delta tardiness per voyage |
| `fcfs_vs_<alg>_operation_comparison.csv` | Delta timing per operasi |

**Khusus CAOASSR** (tambahan):
- `caoassr_rdk_logs.json` — log diagnostik SSR/RDK per iterasi
- `caoassr_rdk_summary.json` — ringkasan aktivitas guidance

---

## 9. Hyperparameter Tuning (`utils/tune_caoa.py`)

Menggunakan **Optuna** (TPE sampler + median pruner) untuk tuning parameter CAOA:

- **Parameter yang dituning**: `alpha`, `beta`, `gamma`, `delta`
- **Parameter fixed**: `N=20`, `initial_energy=10`, `max_FEs=3000`
- **Budget**: 200 trials, 5 repeats per trial, timeout 8 jam
- **Objective**: mean `total_tardiness` dari 5 repeats
- **Storage**: SQLite (`experiments/caoa_tuning.sqlite3`)
- **Parallel workers**: otomatis berdasarkan CPU count
- **Output**: `experiments/caoa_best_params.json`

---

## 10. Eksperimen Statistik

### 10.1 CAOA vs CAOASSR (`experiments/caoa_vs_ssr.py`)

30 independent runs dengan Wilcoxon rank-sum test untuk menguji signifikansi perbedaan performa.

### 10.2 Nonparametric Benchmark (`experiments/test_nonparametric.py`)

Pipeline eksperimen lengkap untuk 3 algoritma:

**Desain eksperimen**:
- 30 runs per algoritma (default), seed 1–30
- **Controlled seed**: setiap seed menghasilkan `initial_pos` yang sama untuk semua algoritma → paired comparison
- Algorithm seed dihitung deterministik dari base seed + algorithm offset

**Uji statistik**:
- **Friedman test**: uji global nonparametrik berpasangan untuk membandingkan seluruh algoritma pada blok seed yang sama.
- **Wilcoxon signed-rank**: uji post-hoc berpasangan karena setiap algoritma memakai initial population yang sama pada seed yang sama.
- **Holm correction**: koreksi multiple comparisons pada p-value post-hoc Wilcoxon.
- **Mann-Whitney U** (Wilcoxon rank-sum): uji distribusi independen/two-sided yang tetap dicatat sebagai pembanding tambahan.
- **Vargha-Delaney A12**: effect size untuk minimasi (>0.5 favors treatment/control yang sedang dilaporkan).
- Magnitude: negligible (<0.06), small (<0.14), medium (<0.21), large (≥0.21)

**Output**:
```
data/results/nonparametric/nonparametric_<timestamp>/
├── raw_results.csv                    # Hasil mentah per run
├── raw_results_partial.csv            # Checkpoint incremental selama eksperimen berjalan
├── paired_by_seed_results.csv        # Hasil berpasangan per seed
├── initial_population_audit.csv       # Audit shared initial population per seed
├── descriptive_statistics.csv         # Statistik deskriptif total tardiness
├── runtime_comparison.csv             # Statistik runtime per algoritma
├── feasibility_error_report.csv       # Ringkasan feasible/error per algoritma
├── errors.csv                         # Detail run yang gagal/infeasible
├── pairwise_nonparametric_tests.csv  # Hasil uji statistik
├── posthoc_wilcoxon_holm_control_based.csv # Post-hoc terhadap control algorithm
├── summary.json                       # Ringkasan lengkap
├── report.md                          # Laporan markdown
├── convergence_analysis_by_run.csv    # Analisis convergence per run
├── convergence_analysis_summary.csv   # Ringkasan convergence per algoritma
├── convergence_summary/              # Mean/std/all convergence per algoritma
│   ├── caoa_mean_convergence.npy
│   ├── caoassr_mean_convergence.npy
│   └── gwo_mean_convergence.npy
├── convergence_mean_comparison.png   # Plot perbandingan mean convergence
└── total_tardiness_boxplot.png       # Boxplot distribusi total tardiness
```

---

## 11. Visualisasi (`utils/plot_convergence.py`)

Membuat plot perbandingan kurva konvergensi:
- **Mode nonparametric**: load mean ± std dari `convergence_summary/`, plot dengan fill_between
- **Mode legacy**: load single-run curve dari masing-masing `data/results/<alg>/`
- Output: `convergence_comparison.png` atau `convergence_mean_comparison.png`

---

## 12. Utilitas Tambahan

| File | Fungsi |
|------|--------|
| `utils/compare_fcfs_caoa.py` | Perbandingan detail FCFS vs optimizer |
| `utils/detect_late_voyage.py` | Identifikasi voyage yang terlambat |
| `utils/detect_overlap.py` | Deteksi overlap schedule (validasi) |
| `utils/plot_voyage_infographic.py` | Visualisasi infografis per voyage |

---

## 13. Alur Data End-to-End

```mermaid
graph TD
    A["data/raw/voyage_data.csv"] -->|data_transformer.py| B["data/processed/jssp_data.csv"]
    A -->|data_transformer.py| C["data/processed/machine_master.csv"]
    A -->|data_transformer.py| D["data/processed/job_target_time.csv"]
    
    E["data/raw/tidal_data.csv"] -->|prepare_tidal.py| F["data/processed/tidal_constraints.csv"]
    G["data/raw/tidal_rules.csv"] -->|prepare_tidal.py| F
    E -->|prepare_tidal.py| H["data/processed/tidal_feasible_windows.csv"]
    E -->|prepare_tidal.py| I["data/processed/tidal_hourly_lookup.csv"]
    
    B -->|data_slicer| J["jssp_data_sliced.csv"]
    D -->|data_slicer| K["job_target_time_sliced.csv"]
    
    J --> L["data_loader.py"]
    C --> L
    K --> L
    
    L -->|df_ops, df_machine, df_target| M["Runner"]
    F --> N["TidalChecker"]
    H --> N
    I --> N
    N --> M
    
    M -->|FCFS| O["Baseline Schedule"]
    M -->|Decoder + Optimizer| P["Optimized Schedule"]
    
    O --> Q["Metrics & Comparison"]
    P --> Q
    Q --> R["data/results/<algorithm>/"]
```

---

## 14. Konsep Kunci: Pemisahan Optimizer dan Decoder

Arsitektur paling penting dalam project ini:

- **Optimizer** (CAOA/CAOASSR/GWO) hanya mengoptimasi **vektor prioritas kontinu** `X ∈ [0,1]^n`. Tidak tahu apa-apa tentang schedule, machine, tidal, dll.
- **Decoder** (`ActiveScheduleDecoder`) mengubah vektor tersebut menjadi **schedule valid** yang memenuhi semua constraint.
- **Fitness function** = `decoder.fitness(X)` = decode + hitung tardiness.

Pemisahan ini memungkinkan:
1. Algoritma optimasi apa pun bisa dipakai selama bisa mengoptimasi fungsi kontinu
2. Semua constraint dunia nyata ditangani oleh decoder, bukan optimizer
3. Perbandingan adil antar algoritma (decoder + metrics sama)

---

## 15. Hasil Benchmark Saat Ini

Bagian ini merekam hasil **single-run runner utama** pada artefak `data/results/<algorithm>/`. Hasil ini berguna untuk membaca output konkret satu eksekusi, sedangkan kesimpulan performa akademik sebaiknya merujuk juga pada eksperimen multi-run nonparametrik pada Bagian 18.

| Method | Total Tardiness | Max Tardiness | Late Voyages | Feasible |
|--------|----------------:|--------------:|-------------:|----------|
| FCFS baseline | 7761.0 | 1732.0 | 40 | ✅ |
| CAOA | 7598.0 | 1732.0 | 40 | ✅ |
| CAOASSR | 7585.0 | 1732.0 | 39 | ✅ |
| GWO | 7593.0 | 1732.0 | 41 | ✅ |

CAOASSR menghasilkan `total_tardiness` terendah dan satu-satunya yang mengurangi jumlah late voyages.

---

## 16. Formulasi Akademik Masalah

Project ini dapat ditulis sebagai varian **Job Shop Scheduling Problem dengan release time, machine capacity, precedence, travel/sailing time, due window, dan tidal hard constraint**.

### 16.1 Himpunan dan Indeks

| Simbol | Makna |
|--------|-------|
| `J` | Himpunan voyage/job |
| `O_j` | Himpunan operasi pada voyage `j` |
| `M` | Himpunan machine/pelabuhan |
| `o = (j, l)` | Operasi ke-`l` pada voyage `j` |
| `m(o)` | Machine/pelabuhan yang harus memproses operasi `o` |

Dalam implementasi, satu voyage direpresentasikan oleh pasangan `(job_id, voyage)`. Ini penting karena satu kapal (`job_id`) dapat memiliki lebih dari satu voyage pada horizon data.

### 16.2 Parameter

| Simbol | Implementasi | Makna |
|--------|--------------|-------|
| `A_lj` | `A_lj` | Arrival/release time operasi |
| `p_lj` | `p_lj` | Durasi proses/sandar |
| `TSail_lj` | `TSail_lj` | Sailing time dari operasi saat ini ke operasi berikutnya |
| `cap_m` | `num_berth` | Kapasitas berth machine `m` |
| `\tau_j` | `\tau_j` | Target durasi penyelesaian voyage |
| `d_j` | `first_arrival_j + \tau_j` | Due time absolut voyage |
| `W_m` | tidal windows | Window pasang surut feasible pada machine `m` |

### 16.3 Variabel Keputusan

Model matematis konseptual dapat memakai:

| Variabel | Makna |
|----------|-------|
| `S_lj` | Start time operasi ke-`l` pada voyage `j` |
| `C_lj` | Completion time operasi ke-`l` pada voyage `j` |
| `Tard_j` | Tardiness voyage `j` |

Namun implementasi optimizer tidak langsung mengoptimasi `S_lj`. Optimizer mengoptimasi vektor random-key/prioritas `X`, lalu decoder mengubah prioritas tersebut menjadi `S_lj` dan `C_lj` yang feasible.

### 16.4 Fungsi Objektif

Objective utama:

```text
minimize total_tardiness = Σ_j max(0, C_j - d_j)
```

dengan:

```text
C_j = completion time operasi terakhir voyage j
d_j = first_arrival_j + \tau_j
```

Objective ini cocok untuk konteks pelayanan voyage karena keterlambatan dihitung pada level penyelesaian voyage, bukan hanya pada level operasi individual.

### 16.5 Constraint Utama

1. **Release time**

```text
S_1j >= A_1j
```

2. **Precedence dan sailing time**

```text
S_(l+1)j >= C_lj + TSail_lj
```

3. **Processing time**

```text
C_lj = S_lj + p_lj
```

4. **Machine capacity**

Pada setiap machine `m`, jumlah operasi yang overlap pada waktu yang sama tidak boleh melebihi `cap_m`.

5. **Tidal hard constraint**

Untuk mode `alur`:

```text
S_lj berada dalam arrival window
C_lj berada dalam departure window
```

Untuk mode `sandar`:

```text
[S_lj, C_lj] overlap dengan minimal satu raw feasible window
```

Jika constraint tidal tidak dapat dipenuhi, schedule dianggap infeasible dan diberi penalti `1e12`.

---

## 17. Asumsi dan Batasan Model

Bagian ini penting untuk proposal dan buku skripsi karena menjelaskan ruang lingkup model secara eksplisit.

### 17.1 Asumsi Operasional

- Setiap operasi merepresentasikan aktivitas kapal pada satu pelabuhan/machine tertentu.
- Urutan operasi dalam voyage sudah diketahui dari data historis dan tidak diubah oleh optimizer.
- Optimizer hanya mengubah prioritas penjadwalan antar operasi eligible, bukan rute kapal.
- Sailing time `TSail_lj` dihitung dari selisih arrival operasi berikutnya terhadap ETD operasi saat ini pada data historis.
- Due time voyage dihitung sebagai arrival pertama voyage ditambah target trayek `\tau_j`.
- Tidal constraint diperlakukan sebagai hard constraint. Schedule yang melanggar tidal tidak diterima.
- Kapasitas machine dibaca dari `machine_master.csv`; pada dataset saat ini kapasitas aktual bernilai 1 untuk semua machine.
- Kapal yang tidak tercantum dalam aturan tidal pada machine tertentu dianggap tidak terkena constraint tidal pada machine tersebut.

### 17.2 Batasan Penelitian

- Model belum mengoptimasi pemilihan rute kapal; rute `A`, `B`, atau `default` ditentukan pada tahap preprocessing.
- Model belum memasukkan biaya operasional, konsumsi bahan bakar, prioritas komersial, atau bobot keterlambatan berbeda per kapal.
- Ketidakpastian cuaca, gangguan pelabuhan, dan perubahan real-time belum dimodelkan secara stokastik.
- Validasi dilakukan pada data historis yang telah diproses menjadi format JSSP; kualitas hasil bergantung pada kualitas raw data ETA/ETD, data tidal, dan aturan target trayek.
- Tidal mode `sandar` dimodelkan sebagai overlap dengan feasible window, bukan kewajiban seluruh interval sandar berada pada kondisi tidal feasible.
- Hasil single-run tidak cukup untuk klaim final performa algoritma; klaim akademik harus mengacu pada multi-run dan uji statistik.

---

## 18. Desain Eksperimen Akademik

### 18.1 Baseline dan Algoritma Pembanding

Eksperimen menggunakan empat pendekatan utama:

| Metode | Peran |
|--------|-------|
| FCFS | Baseline heuristik operasional/event-driven |
| CAOA | Algoritma utama berbasis Crocodile Ambush Optimization Algorithm |
| CAOASSR | Kontribusi pengembangan dengan SSR/RDK guidance |
| GWO | Metaheuristik pembanding eksternal |

Perbandingan antar algoritma dibuat adil karena CAOA, CAOASSR, dan GWO memakai decoder, objective, data, dan constraint yang sama.

### 18.2 Desain Single-Run

Runner utama (`run_insertion_caoa.py`, `run_insertion_caoassr.py`, `run_insertion_gwo.py`) memakai:

| Parameter | Nilai |
|-----------|------:|
| `N` / `pop_size` | 10 |
| `max_iter` | 100 |
| `lb`, `ub` | 0.0, 1.0 |
| `alpha` | 0.79 |
| `beta` | 0.08 |
| `gamma` | 0.05 |
| `delta` | 19.48 |
| `initial_energy` | 10 |
| `IT` CAOASSR | 10 |
| `elite_size` CAOASSR | 5 |

### 18.3 Desain Multi-Run Nonparametrik

Eksperimen statistik pada `experiments/test_nonparametric.py` menggunakan desain:

- 30 run per algoritma, dengan seed 1 sampai 30.
- Setiap seed menghasilkan `initial_pos` yang sama untuk semua algoritma.
- Perbandingan dapat dibaca sebagai paired comparison karena setiap algoritma diuji pada initial population yang sepadan untuk seed yang sama.
- Algorithm seed dibuat deterministik dengan offset per algoritma (`seed + 100000` untuk CAOA, `seed + 200000` untuk CAOASSR, `seed + 300000` untuk GWO).
- Initial population diaudit melalui SHA-256 dan `initial_population_audit.csv`; pada artefak terbaru semua seed memiliki satu hash yang sama untuk ketiga algoritma.
- Output disimpan pada `data/results/nonparametric/nonparametric_<timestamp>/`.

Parameter CAOA/CAOASSR pada pipeline nonparametrik berbeda dari runner single-run:

| Parameter | Nilai |
|-----------|------:|
| `N` / `population_size` | 10 |
| `max_iter` | 250 |
| `max_FEs` | 100000 |
| `alpha` | 0.79 |
| `beta` | 0.07 |
| `gamma` | 0.06 |
| `delta` | 13.12 |
| `initial_energy` | 10 |
| `IT` CAOASSR | 10 |
| `elite_size` CAOASSR | 5 |

Perbedaan ini perlu disebutkan dalam skripsi agar pembaca tidak mencampur hasil single-run dengan hasil statistik.

### 18.4 Uji Statistik

Pipeline nonparametrik menghasilkan:

| Uji | Fungsi |
|-----|--------|
| Friedman test | Uji global nonparametrik berpasangan untuk mendeteksi perbedaan performa antar semua algoritma |
| Wilcoxon signed-rank | Uji post-hoc berpasangan berdasarkan seed yang sama |
| Holm correction | Koreksi p-value post-hoc agar family-wise error rate terkendali |
| Mann-Whitney U / Wilcoxon rank-sum | Uji tambahan untuk membandingkan distribusi dua sampel independen |
| Vargha-Delaney A12 | Mengukur effect size/stochastic superiority untuk minimasi |

Interpretasi A12 pada project ini:

```text
A12 > 0.5 berarti treatment/control yang sedang dilaporkan cenderung menghasilkan total_tardiness lebih rendah.
```

Magnitude effect size:

| Jarak dari 0.5 | Magnitude |
|----------------|-----------|
| `< 0.06` | negligible |
| `< 0.14` | small |
| `< 0.21` | medium |
| `>= 0.21` | large |

---

## 19. Ringkasan Hasil Statistik Terbaru

Artefak terbaru yang relevan berada pada:

```text
data/results/nonparametric/nonparametric_20260513_104000/report.md
```

Konfigurasi utama artefak:

| Item | Nilai |
|------|------:|
| Generated at | 2026-05-13 13:29:04 |
| Runs per algorithm | 30 |
| Seeds | 1 sampai 30 |
| Control algorithm post-hoc | CAOASSR |
| Alpha | 0.05 |

Friedman global test:

| Metric | Nilai |
|--------|------:|
| n blocks | 30 |
| k algorithms | 3 |
| Statistic | 23.3577981651 |
| p-value | 0.0000084707 |
| Significant at alpha=0.05 | True |

Average rank Friedman (lebih rendah lebih baik karena objective diminimasi):

| Algorithm | Average Rank |
|-----------|-------------:|
| CAOA | 2.133333 |
| CAOASSR | 1.350000 |
| GWO | 2.516667 |

Descriptive statistics 30-run total tardiness:

| Algorithm | n | Mean Total Tardiness | Std | Median | Min | Max |
|-----------|--:|---------------------:|----:|-------:|----:|----:|
| CAOA | 30 | 5763.500000 | 7.384747 | 5760.000000 | 5756.000000 | 5783.000000 |
| CAOASSR | 30 | 5757.466667 | 2.956388 | 5756.500000 | 5756.000000 | 5772.000000 |
| GWO | 30 | 5773.833333 | 14.241957 | 5773.000000 | 5756.000000 | 5801.000000 |

Pairwise result:

| Treatment | Control | Rank-Sum p | Signed-Rank p | A12 | Magnitude | Mean Delta |
|-----------|---------|-----------:|--------------:|----:|-----------|-----------:|
| CAOA | CAOASSR | 0.0000011923 | 0.0000262960 | 0.145556 | large | 6.033333 |
| CAOA | GWO | 0.0104368484 | 0.0020559635 | 0.692222 | medium | -10.333333 |
| CAOASSR | GWO | 0.0000011033 | 0.0000343977 | 0.858889 | large | -16.366667 |

Control-based post-hoc terhadap CAOASSR:

| Control | Comparator | Signed-Rank p | Holm Adjusted p | Holm Reject | A12 Control Better | Magnitude | Mean Delta |
|---------|------------|--------------:|----------------:|-------------|-------------------:|-----------|-----------:|
| CAOASSR | CAOA | 0.0000262960 | 0.0000525921 | True | 0.854444 | large | -6.033333 |
| CAOASSR | GWO | 0.0000343977 | 0.0000525921 | True | 0.858889 | large | -16.366667 |

Feasibility/error:

| Algorithm | Runs | Feasible Success | Infeasible/Error | Success Rate |
|-----------|-----:|-----------------:|-----------------:|-------------:|
| CAOA | 30 | 30 | 0 | 1.000000 |
| CAOASSR | 30 | 30 | 0 | 1.000000 |
| GWO | 30 | 30 | 0 | 1.000000 |

Ringkasan convergence:

| Algorithm | Mean Initial Best | Mean Final Best | Median Best Iteration | Mean Absolute Improvement |
|-----------|------------------:|----------------:|----------------------:|--------------------------:|
| CAOA | 5876.100000 | 5763.500000 | 131.500000 | 112.600000 |
| CAOASSR | 5880.766667 | 5757.466667 | 131.500000 | 123.300000 |
| GWO | 5925.433333 | 5773.833333 | 88.000000 | 151.600000 |

Interpretasi:

- CAOASSR memiliki mean `total_tardiness` terendah dan standar deviasi paling kecil.
- Friedman test signifikan, sehingga terdapat perbedaan performa global antar algoritma.
- CAOASSR lebih baik dari CAOA dan GWO pada post-hoc Wilcoxon berpasangan setelah koreksi Holm; keduanya memiliki effect size large.
- Pada tabel pairwise, mean delta negatif menguntungkan treatment. Karena itu CAOA lebih baik dari GWO, tetapi CAOA lebih buruk dari CAOASSR karena baris `CAOA` vs `CAOASSR` memiliki mean delta positif.
- Seluruh run pada artefak terbaru feasible dan tidak mencatat error.

Catatan artefak: `experiments/nonparametric_summary.csv` tampaknya merupakan artefak eksperimen lama/legacy karena skala nilai objective-nya berbeda jauh dari report terbaru. Untuk penulisan skripsi, gunakan artefak nonparametrik terbaru yang timestamp dan konfigurasinya jelas.

---

## 20. Kontribusi Penelitian yang Bisa Ditonjolkan

Kontribusi yang paling kuat untuk ditulis dalam proposal/skripsi:

1. **Formulasi JSSP untuk penjadwalan voyage maritim**
   - Voyage kapal dimodelkan sebagai job.
   - Kunjungan pelabuhan dimodelkan sebagai operasi.
   - Pelabuhan dimodelkan sebagai machine dengan kapasitas berth.

2. **Decoder aktif berbasis random-key priority**
   - Optimizer menghasilkan vektor kontinu.
   - Decoder mengubah vektor menjadi schedule feasible.
   - Semua constraint operasional ditangani secara konsisten di decoder.

3. **Integrasi hard constraint pasang surut**
   - Mendukung mode `alur` dan `sandar`.
   - Menggunakan preprocessing feasible windows agar pengecekan saat runtime efisien.

4. **Pengembangan CAOASSR**
   - Menambahkan elite archive, diversity diagnostics, search space reduction, dan knowledge-guided reinitialisation.
   - Bertujuan mengurangi stagnasi dan memperbaiki eksploitasi informasi dari solusi elite.

5. **Evaluasi berbasis baseline dan statistik**
   - FCFS digunakan sebagai baseline operasional.
   - GWO digunakan sebagai pembanding metaheuristik.
   - Multi-run nonparametrik digunakan untuk mendukung klaim performa.

---

## 21. Reproducibility Guide

Urutan kerja yang dapat ditulis sebagai prosedur eksperimen:

```bash
python3 preprocessing/data_transformer.py
python3 preprocessing/data_slicer_default.py
python3 preprocessing/prepare_tidal.py
python3 run_insertion_caoa.py
python3 run_insertion_caoassr.py
python3 run_insertion_gwo.py
python3 utils/plot_convergence.py
```

Untuk eksperimen statistik:

```bash
python3 experiments/test_nonparametric.py --runs 30
```

Pastikan file input tersedia:

```text
data/raw/voyage_data.csv
data/raw/tidal_data.csv
data/raw/tidal_rules.csv
```

Dependency utama:

```text
numpy
pandas
matplotlib
scipy
optuna
```

Jika menulis di skripsi, sebutkan:

- hardware/CPU yang digunakan,
- versi Python,
- jumlah run,
- seed,
- parameter algoritma,
- dataset slice yang dipakai,
- path artefak hasil eksperimen.

---

## 22. Mapping ke Struktur Skripsi

Dokumen ini dapat dipakai sebagai sumber untuk beberapa bab:

| Bagian Skripsi | Materi dari Dokumen Ini |
|----------------|-------------------------|
| Bab 1 Pendahuluan | Motivasi penjadwalan voyage, keterlambatan, kebutuhan optimasi |
| Bab 2 Tinjauan Pustaka | JSSP, metaheuristik, CAOA, GWO, tidal constraint, tardiness |
| Bab 3 Metodologi | Pipeline data, formulasi masalah, decoder, optimizer, desain eksperimen |
| Bab 4 Hasil dan Pembahasan | Benchmark single-run, hasil nonparametrik, convergence, interpretasi tardiness |
| Bab 5 Kesimpulan | Keunggulan CAOASSR, batasan penelitian, saran pengembangan |

Bagian yang paling siap dipakai untuk Bab 3 adalah:

- Pipeline preprocessing
- Decoder dan feasibility
- Formulasi akademik masalah
- Desain eksperimen
- Uji statistik

Bagian yang paling siap dipakai untuk Bab 4 adalah:

- Hasil benchmark single-run
- Ringkasan hasil statistik terbaru
- Output artefak dan visualisasi convergence

---

## 23. Checklist Kelengkapan untuk Proposal dan Buku Skripsi

Sebelum dokumen ini dipakai sebagai context final, pastikan hal-hal berikut sudah diputuskan:

| Item | Status Saat Ini | Catatan |
|------|-----------------|---------|
| Judul final penelitian | Belum ditulis di dokumen | Perlu disesuaikan dengan istilah kampus |
| Rumusan masalah | Belum eksplisit | Bisa diturunkan dari objective dan gap FCFS |
| Tujuan penelitian | Belum eksplisit | Harus menyebut minimasi tardiness dan evaluasi CAOASSR |
| Batasan masalah | Sudah ada awal | Perlu disesuaikan dengan arahan dosen |
| Dataset final | Sudah jelas | Default: sliced wilayah Timur, `max_layers=10` |
| Metode pembanding | Sudah jelas | FCFS, CAOA, GWO |
| Kontribusi metode | Sudah jelas | CAOASSR + decoder + tidal hard constraint |
| Uji statistik | Sudah jelas | Friedman, Wilcoxon signed-rank post-hoc, Holm correction, Mann-Whitney U, A12 |
| Hasil final | Sudah dipilih sementara | Gunakan artefak `nonparametric_20260513_104000` untuk klaim akademik terbaru |
| Keterbatasan | Sudah ditambahkan | Perlu dinarasikan ulang di Bab 5 |

Dokumen ini sekarang dapat dipakai bukan hanya sebagai konteks teknis repository, tetapi juga sebagai kerangka referensi akademik untuk menyusun proposal dan buku skripsi.
