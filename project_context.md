# Project Context - CAOA JSSP Engine

Terakhir diperbarui: 2026-05-22.

Dokumen ini menjelaskan mekanisme teknis repository `caoa_jssp_engine` dengan fokus pada proses optimasi, formulasi matematis, perilaku kode, dan interpretasi hasil. Tujuannya bukan hanya mendeskripsikan file, tetapi menjelaskan bagaimana data voyage diubah menjadi problem JSSP, bagaimana vektor kontinu optimizer diterjemahkan menjadi schedule, bagaimana constraint dijaga, dan bagaimana hasil algoritma dibaca secara statistik.

---

## 1. Inti Teknis Project

Project ini menyelesaikan penjadwalan voyage kapal sebagai Job Shop Scheduling Problem (JSSP) dengan hard constraint pasang surut. Dalam implementasi, optimizer tidak langsung menentukan waktu mulai operasi. Optimizer hanya menghasilkan vektor prioritas kontinu. Schedule aktual dibentuk oleh decoder.

Arsitektur konseptual:

```text
raw voyage data
  -> preprocessing
  -> JSSP operation table
  -> random-key optimizer
  -> active schedule decoder
  -> feasible timetable
  -> tardiness metrics
  -> statistical comparison
```

Pemisahan ini penting:

- Optimizer bekerja pada ruang kontinu `[0, 1]^n`.
- Decoder bertanggung jawab penuh terhadap feasibility schedule.
- Semua algoritma pembanding menggunakan decoder dan objective yang sama.
- Klaim performa algoritma menjadi lebih adil karena perbedaannya ada pada strategi pencarian, bukan pada evaluator.

Dalam kode, pemisahan ini muncul pada pola berikut:

```python
best_score, best_position, convergence_curve = optimizer(...)
schedule_df, metrics = decoder.decode_from_continuous(best_position)
```

Interpretasinya:

- `best_position` adalah representasi solusi dalam bentuk random-key.
- `schedule_df` adalah solusi operasional yang bisa dibaca sebagai jadwal.
- `metrics["total_tardiness"]` adalah nilai objektif yang diminimasi.

---

## 2. Formulasi Matematis Problem

### 2.1 Himpunan

Dalam implementasi, satu job tidak cukup direpresentasikan oleh `job_id` saja karena satu kapal dapat memiliki banyak voyage. Karena itu job efektif adalah pasangan `(job_id, voyage)`.

| Simbol | Implementasi | Makna |
|---|---|---|
| `J` | pasangan `(job_id, voyage)` | himpunan voyage/job |
| `O_j` | operasi dengan `op_seq` pada voyage `j` | urutan kunjungan pelabuhan |
| `M` | `machine_id` | himpunan pelabuhan logis |
| `o = (j, l)` | `(job_id, voyage, op_seq)` | operasi ke-`l` pada voyage `j` |
| `m(o)` | `machine_id` | machine tempat operasi diproses |

### 2.2 Parameter

| Simbol | Kolom kode | Makna |
|---|---|---|
| `A_lj` | `A_lj` | arrival/release time operasi |
| `p_lj` | `p_lj` | durasi proses/sandar |
| `TSail_lj` | `TSail_lj` | waktu pelayaran menuju operasi berikutnya |
| `cap_m` | `num_berth` | kapasitas paralel machine |
| `T_j` | `T_j` | target durasi penyelesaian voyage |
| `d_j` | `first_arrival_j + T_j` | due time absolut voyage |
| `W_m` | tidal windows | window pasang surut feasible |

Semua waktu berada dalam satuan jam relatif terhadap:

```text
T_ZERO = 2025-01-01 00:00:00
```

### 2.3 Variabel Schedule

| Variabel | Makna |
|---|---|
| `S_lj` | waktu mulai operasi |
| `C_lj` | waktu selesai operasi |
| `Tard_j` | tardiness voyage |

Hubungan dasar:

```text
C_lj = S_lj + p_lj
```

Release time untuk operasi pertama:

```text
S_1j >= A_1j
```

Precedence dan sailing time:

```text
S_(l+1)j >= C_lj + TSail_lj
```

Capacity:

```text
count({o pada machine m yang overlap pada waktu t}) <= cap_m
```

Objective:

```text
minimize total_tardiness

total_tardiness = sum_j Tard_j
Tard_j = max(0, C_j - d_j)
d_j = first_arrival_j + T_j
```

Catatan kode terbaru:

- Jika kolom `is_docking` tersedia, `C_j` dihitung dari completion operasi non-docking terakhir.
- Operasi docking tetap dijadwalkan dan tetap memakan kapasitas machine.
- Docking tidak menjadi referensi keterlambatan voyage dalam metrics.

Interpretasi:

Objective ini mengukur keterlambatan penyelesaian voyage terhadap target trayek. Karena tardiness memakai fungsi `max(0, ...)`, penyelesaian lebih cepat tidak memberi reward eksplisit; hanya keterlambatan yang dihukum.

---

## 3. Representasi Solusi: Random-Key Priority

Optimizer tidak menghasilkan `S_lj` secara langsung. Setiap solusi adalah vektor:

```text
X = [x_1, x_2, ..., x_n], x_i in [0, 1]
n = jumlah operasi
```

Decoder membangun `L_ref`, yaitu daftar referensi operasi:

```text
L_ref[i] = (job_id, voyage, op_seq)
```

Maka:

```text
x_i = prioritas operasi L_ref[i]
```

Aturan prioritas:

```text
nilai x_i lebih kecil -> operasi lebih diprioritaskan
```

Tetapi prioritas tidak boleh melanggar precedence. Jika operasi ke-3 punya prioritas paling kecil, operasi itu tetap tidak eligible sebelum operasi ke-1 dan ke-2 selesai.

Interpretasi teknis:

- Random-key membuat metaheuristik kontinu bisa dipakai untuk problem sequencing diskrit.
- Dua vektor yang dekat secara numerik belum tentu menghasilkan schedule yang dekat secara operasional, karena decoder memiliki banyak aturan diskrit: eligible set, capacity slot, tidal window, dan tie-break.
- Karena itu pencarian optimizer sebenarnya berlangsung di ruang kontinu, tetapi fitness landscape yang dilihat optimizer berasal dari proses decoding diskrit.

Konsekuensi:

- Fitness bisa bersifat tidak halus.
- Perubahan kecil pada `X` bisa mengubah urutan operasi eligible.
- Stagnasi bisa terjadi ketika banyak vektor berbeda menghasilkan schedule yang sama atau sangat mirip.
- CAOASSR mencoba menangani hal ini melalui archive, diversity signal, dan knowledge-guided reinitialisation.

---

## 4. Data Runtime dan Struktur Input

### 4.1 File Runtime yang Dibaca Kode

`utils/data_loader.py` membaca tiga file utama dari `data_dir`:

```text
<data_dir>/jssp_data_sliced.csv
<data_dir>/machine_master.csv
<data_dir>/job_target_time_sliced.csv
```

Perilaku loader:

- `TSail_lj` kosong diisi `0.0`.
- `is_docking` dibaca jika tersedia; jika tidak, dihitung sebagai `p_lj > 90`.
- `ship_name` dibaca jika tersedia.
- Data operasi diurutkan berdasarkan `job_id`, `voyage`, `op_seq`.
- Pasangan `(job_id, voyage)` pada operasi dan target harus identik.

Validasi pasangan target penting karena metrics menghitung tardiness per voyage. Jika schedule mengandung voyage tanpa target, atau target tidak punya operasi, hasil objective akan ambigu. Karena itu loader langsung menghentikan runtime dengan `ValueError`.

### 4.2 Status Data Aktual

Artefak full processed:

| File | Ukuran |
|---|---:|
| `data/processed/jssp_data.csv` | 8542 operasi |
| `data/processed/job_target_time.csv` | 583 target voyage |
| `data/processed/machine_master.csv` | 82 machine |
| `data/processed/tidal_constraints.csv` | 28 aturan |
| `data/processed/tidal_feasible_windows.csv` | 6330 window |
| `data/processed/tidal_hourly_lookup.csv` | 140160 baris |

Distribusi operasi full dataset:

| Wilayah | Operasi |
|---|---:|
| Timur | 3931 |
| Tengah | 3410 |
| Barat | 1201 |

Kapasitas machine:

| `num_berth` | Jumlah machine |
|---:|---:|
| 1 | 74 |
| 5 | 8 |

Catatan workspace:

- File top-level `data/processed/jssp_data_sliced.csv` dan `data/processed/job_target_time_sliced.csv` tidak ada saat dokumen ini diperbarui.
- Runner utama tetap mengharapkan dua file tersebut.
- Slice harus dibangkitkan ulang sebelum menjalankan runner.

### 4.3 Slice Bulanan

Folder slice bulanan yang tersedia:

| Bulan | Operasi | Jobs | Voyage |
|---|---:|---:|---:|
| jan | 624 | 25 | 44 |
| feb | 595 | 21 | 40 |
| mar | 818 | 25 | 54 |
| apr | 770 | 25 | 50 |
| may | 680 | 25 | 51 |
| jun | 703 | 25 | 52 |
| jul | 773 | 23 | 54 |
| aug | 704 | 23 | 49 |
| sep | 745 | 24 | 47 |
| oct | 703 | 23 | 47 |
| nov | 775 | 25 | 53 |
| dec | 652 | 24 | 42 |

Namun nama file di folder bulanan berbentuk:

```text
data/processed/jan/jssp_data_jan.csv
data/processed/jan/job_target_time_jan.csv
```

Nama tersebut belum langsung cocok dengan loader yang mencari:

```text
jssp_data_sliced.csv
job_target_time_sliced.csv
```

Pilihan teknis:

1. Generate slice ke nama standar runtime.
2. Salin/rename file bulanan ke nama standar pada folder eksperimen.
3. Modifikasi loader agar menerima parameter nama file.

---

## 5. Preprocessing: Dari Raw Voyage ke JSSP

### 5.1 Data Transformer

File:

```text
preprocessing/data_transformer.py
```

Fungsi teknis:

1. Membaca `data/raw/voyage_data.csv`.
2. Parsing ETA dan ETD dari format tanggal/jam raw.
3. Mengubah timestamp menjadi hour offset dari `T_ZERO`.
4. Menghitung:

```text
A_lj = ETA_lj - T_ZERO
p_lj = ETD_lj - ETA_lj
TSail_lj = ETA_(l+1)j - ETD_lj
```

5. Membentuk `job_id` dari kapal.
6. Membentuk `machine_id` dari pelabuhan logis.
7. Menandai operasi docking.
8. Menentukan `rute`, `layer_id`, dan `wilayah_kapal`.
9. Menghasilkan `T_j` dari target trayek.

Output:

```text
data/processed/jssp_data.csv
data/processed/machine_master.csv
data/processed/job_target_time.csv
```

Interpretasi:

Preprocessing mengubah data historis menjadi problem scheduling deterministik. Pada tahap ini rute dan urutan operasi sudah diputuskan. Optimizer tidak mengubah rute kapal; optimizer hanya menentukan prioritas antar operasi yang sedang eligible.

### 5.2 Slicer Layer

File:

```text
preprocessing/data_slicer_layer.py
```

Mekanisme:

- Filter operasi dengan `layer_id < max_layers`.
- Opsional filter `wilayah_kapal`.
- Remap `job_id` agar padat mulai dari 0.
- Sort operasi berdasarkan `job_id`, `voyage`, `is_docking_sort`, `A_lj`.
- Hitung ulang `op_seq` per `(job_id, voyage)`.
- Target `T_j` ikut difilter agar pasangan voyage tetap identik.

Contoh:

```bash
python3 preprocessing/data_slicer_layer.py --region Timur --max-layers 10
```

Output default:

```text
data/processed/jssp_data_sliced.csv
data/processed/job_target_time_sliced.csv
```

Interpretasi:

Slicer layer mengontrol kompleksitas instance. Dengan membatasi layer, problem menjadi lebih kecil tetapi tetap mempertahankan struktur repeated machine visit yang penting untuk JSSP.

### 5.3 Slicer Bulan

File:

```text
preprocessing/data_slicer_month.py
```

Mekanisme:

- Hitung bulan operasi dari `A_lj`.
- Untuk setiap `(job_id, voyage)`, tentukan bulan dominan berdasarkan jumlah operasi.
- Jika terjadi seri, bulan yang muncul paling awal dalam urutan arrival dipilih.
- Pilih voyage yang bulan dominannya berada dalam rentang `from_bulan` sampai `to_bulan`.
- Remap `job_id`.
- Hitung ulang `op_seq`.

Contoh membuat file runtime Januari:

```bash
python3 preprocessing/data_slicer_month.py \
  --from-bulan 1 \
  --to-bulan 1 \
  --out-data-path data/processed/jssp_data_sliced.csv \
  --out-target-path data/processed/job_target_time_sliced.csv
```

Interpretasi:

Slicer bulan cocok untuk eksperimen berbasis horizon waktu. Karena seluruh operasi dari voyage terpilih ikut dibawa, struktur voyage tetap utuh walaupun pemilihan didasarkan pada bulan dominan.

### 5.4 Tidal Preprocessing

File:

```text
preprocessing/prepare_tidal.py
```

Tujuan:

Mengubah data elevasi pasang surut per jam menjadi window feasibility yang cepat digunakan saat decoding.

Konsep:

```text
jam feasible jika tidal_elevation >= E_min
```

Jam feasible berurutan digabung menjadi interval:

```text
raw_window = [raw_start, raw_end]
```

Untuk mode `alur`:

```text
arrival_window   = [raw_start + buffer_time, raw_end]
departure_window = [raw_start, raw_end - buffer_time]
```

Untuk mode `sandar`:

```text
raw_window dipakai langsung untuk pengecekan overlap
```

Output:

```text
tidal_constraints.csv
tidal_feasible_windows.csv
tidal_hourly_lookup.csv
```

Interpretasi:

Preprocessing tidal memindahkan beban komputasi dari runtime ke tahap awal. Decoder tidak menghitung ulang elevasi pasang surut, tetapi hanya mencari window feasible berikutnya.

---

## 6. Decoder: Mekanisme Konversi Prioritas ke Schedule

File:

```text
engine/decoder_insertion.py
```

Kelas utama:

```text
ActiveScheduleDecoder
```

Decoder adalah komponen paling penting karena ia mendefinisikan mapping:

```text
X -> schedule -> total_tardiness
```

### 6.1 Struktur Internal Decoder

Saat inisialisasi, decoder membangun:

| Struktur | Isi | Fungsi |
|---|---|---|
| `self.n_ops` | jumlah operasi | dimensi vektor random-key |
| `self.jobs` | daftar `(job_id, voyage)` | unit precedence |
| `self._op_data` | dictionary operasi | akses cepat parameter operasi |
| `self._job_n_ops` | jumlah operasi per voyage | batas `op_seq` |
| `self._machine_capacity` | `machine_id -> num_berth` | capacity check |
| `self._job_target` | target `T_j` | metrics |
| `self.L_ref` | daftar `(job_id, voyage, op_seq)` | mapping random-key |
| `self._first_op` | operasi pertama tiap voyage | release awal |

Mapping prioritas dibuat di awal decoding:

```python
priority_map = {key: X[i] for i, key in enumerate(self.L_ref)}
```

### 6.2 Eligible Operation Set

Pada setiap langkah decoding, hanya satu operasi dari setiap voyage yang bisa eligible:

```text
eligible_j = operasi berikutnya yang predecessor-nya sudah selesai
```

Jika `op_seq` adalah operasi pertama:

```text
release_h = A_lj
```

Jika bukan operasi pertama:

```text
release_h = C_prev + TSail_prev
```

Eligible set:

```text
E = {(priority, release_h, job_id, voyage, op_seq)}
```

Decoder memilih:

```text
argmin_E (priority, release_h, job_id, voyage, op_seq)
```

Interpretasi:

- Random-key menentukan prioritas utama.
- `release_h` menjadi tie-break agar operasi yang lebih siap lebih dulu jika prioritas sama.
- `job_id`, `voyage`, `op_seq` membuat hasil deterministik.

### 6.3 Slot Search pada Machine

Setelah operasi dipilih, decoder mencari waktu mulai paling awal pada machine.

Kandidat start dibentuk dari:

```text
release_h
end time operasi yang sudah terjadwal pada machine dan end >= release_h
```

Dalam kode:

```python
candidates = {release_h}
for _, end_h, _, _, _ in timeline:
    if end_h >= release_h:
        candidates.add(end_h)
```

Interpretasi:

Decoder memakai active schedule construction. Ia tidak mencoba semua waktu kontinu, tetapi hanya titik yang relevan:

- waktu operasi siap;
- waktu machine berpotensi membuka kapasitas.

Ini membuat pencarian slot efisien dan tetap menjaga logika earliest feasible start.

### 6.4 Capacity Check

Untuk interval kandidat `[start_h, end_h]`, decoder mengecek operasi lain pada machine yang overlap.

Interval overlap jika:

```text
existing_end > start_h dan existing_start < end_h
```

Decoder membuat event:

```text
(overlap_start, +1)
(overlap_end, -1)
```

Lalu sweep time:

```text
active overlap count tidak boleh >= capacity pada subinterval kandidat
```

Jika kapasitas belum penuh di seluruh interval, slot feasible.

Interpretasi:

Pengecekan ini mendukung `num_berth > 1`. Machine tidak harus hanya satu operasi. Jika `num_berth = 5`, hingga lima operasi dapat overlap selama intervalnya tidak melewati kapasitas.

### 6.5 Tidal Integration

Decoder melakukan dua pencarian:

```text
capacity_ready = earliest feasible slot tanpa tidal
start_h        = earliest feasible slot dengan tidal
```

Lalu delay dipisahkan:

```text
congestion_wait = max(0, capacity_ready - arrival_h)
tidal_wait      = max(0, start_h - capacity_ready)
```

Interpretasi:

Pembagian ini penting untuk analisis operasional:

- `congestion_wait` berasal dari kapasitas berth.
- `tidal_wait` berasal dari constraint pasang surut setelah kapasitas memungkinkan.

Jika tidal window tidak ditemukan:

```text
metrics = build_infeasible_metrics("tidal_window_not_found:...")
```

Schedule infeasible diberi penalti:

```text
total_tardiness = 1e12
```

### 6.6 Pseudocode Decoder

```text
input: X
priority_map = map L_ref to X
machine_schedules = empty timeline per machine
next_op_by_job = first operation of every voyage
scheduled_ops = {}

while scheduled_ops < n_ops:
    eligible_ops = []

    for each voyage:
        op = next_op_by_job[voyage]
        release = A_lj if first op else C_prev + TSail_prev
        if predecessor ready:
            eligible_ops.add(priority, release, op)

    if eligible_ops empty:
        return infeasible

    selected = min eligible by priority and tie-break
    capacity_ready = earliest slot without tidal
    start = earliest slot with tidal

    if start == inf:
        return infeasible

    completion = start + p_lj
    insert interval into machine timeline
    update scheduled_ops
    update next_op_by_job
    record S_lj, C_lj, waits

return schedule, compute_schedule_metrics(schedule)
```

### 6.7 Interpretasi Fitness Landscape

Fitness function yang dilihat optimizer adalah:

```text
f(X) = total_tardiness(decode(X))
```

Ini bukan fungsi kontinu biasa. Ada beberapa sumber diskontinuitas:

- urutan eligible operation berubah ketika prioritas random-key berubah;
- slot capacity berubah saat operasi bergeser;
- tidal window dapat melompat ke window berikutnya;
- tardiness memakai `max(0, ...)`.

Karena itu optimizer harus tahan terhadap landscape yang kasar. CAOA menyediakan eksplorasi lewat noise `beta` dan reinitialisation. CAOASSR menambahkan knowledge-guided reinitialisation agar restart tidak selalu buta.

---

## 7. Metrics: Objective dan Feasibility

File:

```text
engine/metrics.py
```

Fungsi:

```text
compute_schedule_metrics(schedule_df, job_target)
build_infeasible_metrics(reason)
```

### 7.1 Tardiness Calculation

Untuk setiap voyage:

```text
first_arrival = min(A_lj)
due = first_arrival + T_j
```

Jika `is_docking` tersedia:

```text
C_j = max(C_lj untuk operasi non-docking)
```

Jika semua operasi docking:

```text
tardiness = 0
```

Jika tidak ada `is_docking`:

```text
C_j = max(C_lj semua operasi)
```

Tardiness:

```text
Tard_j = max(0, C_j - due)
```

Aggregat:

```text
total_tardiness = sum(Tard_j)
max_tardiness = max(Tard_j)
late_voyage_count = count(Tard_j > 0)
```

### 7.2 Infeasible Metrics

Jika decoder atau FCFS gagal:

```text
total_tardiness = 1e12
max_tardiness = 1e12
is_feasible = False
infeasible_reason = reason
penalty_tardiness = 1e12
```

Interpretasi:

Penalty besar membuat optimizer secara otomatis menghindari solusi yang tidak feasible. Runner juga memakai `ensure_feasible(...)` agar hasil final yang disimpan tidak diam-diam invalid.

---

## 8. Tidal Checker: Hard Constraint Pasang Surut

File:

```text
engine/tidal_checker.py
```

`TidalChecker` memuat:

```text
tidal_constraints.csv
tidal_feasible_windows.csv
tidal_hourly_lookup.csv
```

### 8.1 Constraint Scope

Constraint berlaku pada kombinasi:

```text
machine_id dan ship_name
```

Jika machine tidak punya tidal constraint:

```text
always feasible
```

Jika machine punya constraint tetapi `ship_name` tidak terdaftar:

```text
constraint tidak diterapkan untuk kapal tersebut
```

### 8.2 Mode Alur

Untuk mode `alur`, operasi feasible jika:

```text
start_h in arrival_window
end_h   in departure_window
```

Kondisi ini merepresentasikan batas kapal masuk dan keluar alur.

Secara matematis:

```text
exists a in A_m: a.start <= S_lj <= a.end
exists d in D_m: d.start <= C_lj <= d.end
```

### 8.3 Mode Sandar

Untuk mode `sandar`, operasi feasible jika interval proses overlap dengan raw feasible window:

```text
[S_lj, C_lj] overlap [w_start, w_end]
```

Secara matematis:

```text
S_lj < w_end and C_lj > w_start
```

Catatan batasan:

Mode ini tidak mensyaratkan seluruh durasi sandar berada dalam window feasible. Yang disyaratkan adalah overlap minimal satu raw window.

### 8.4 find_next_start

Decoder tidak hanya mengecek feasible/tidak, tetapi perlu mencari waktu mulai berikutnya:

```text
find_next_start(machine_id, earliest_h, duration_h, ship_name)
```

Untuk machine non-tidal:

```text
return earliest_h
```

Untuk tidal:

- mode `alur`: cari kombinasi arrival window dan departure window yang membuat start dan completion feasible;
- mode `sandar`: cari raw window yang overlap dengan interval proses.

Interpretasi:

Tidal checker berperan sebagai operator proyeksi waktu. Kandidat start dari decoder dapat digeser ke waktu feasible terdekat akibat pasang surut.

---

## 9. FCFS Baseline

File:

```text
engine/fcfs.py
```

FCFS dipakai sebagai baseline operasional, bukan sebagai optimizer.

### 9.1 Mekanisme Event-Driven

Event queue memakai heap:

```text
(time, event_type, counter, job_key, op_seq)
```

Jenis event:

| `event_type` | Makna |
|---:|---|
| 0 | arrival operation |
| 1 | completion operation |

Alur:

1. Masukkan arrival operasi pertama semua voyage ke heap.
2. Pop event paling awal.
3. Jika arrival:
   - jika berth tersedia, jadwalkan;
   - jika tidal ada, geser start ke window feasible;
   - jika berth penuh, masukkan antrean machine.
4. Jika completion:
   - push arrival operasi berikutnya dengan `C_lj + TSail_lj`;
   - proses antrean machine jika ada;
   - jika antrean kosong, kurangi active berth.

### 9.2 Perbedaan FCFS dan Decoder Optimizer

FCFS:

- urutan ditentukan oleh waktu arrival dan antrean;
- tidak memiliki variabel keputusan global;
- cocok sebagai baseline operasional.

Decoder optimizer:

- urutan antar eligible operation dipengaruhi random-key;
- dapat menunda operasi tertentu secara implisit karena prioritas;
- mencari urutan yang menurunkan tardiness total.

Interpretasi:

FCFS menjawab "apa yang terjadi jika operasi dilayani sesuai kedatangan". Optimizer menjawab "apakah ada urutan pelayanan lain yang tetap feasible tetapi menurunkan keterlambatan".

---

## 10. CAOA: Mekanisme Optimasi Dasar

File:

```text
engine/caoa.py
```

Fungsi:

```text
CAOA(N, max_iter, lb, ub, dim, fobj, alpha, beta, gamma, delta, initial_energy, max_FEs, initial_pos)
```

### 10.1 State Populasi

Populasi:

```text
pos_i in [lb, ub]^dim, i = 1..N
```

Energi:

```text
energy_i = initial_energy
```

Fitness:

```text
fit_i = fobj(pos_i)
```

Dalam project ini:

```text
fobj(pos_i) = decoder.decode_from_continuous(pos_i).total_tardiness
```

### 10.2 Leader Selection

CAOA memilih leader secara probabilistik berdasarkan fitness.

Kode:

```python
f_shifted = fitness - np.min(fitness)
probs = 1.0 / (1.0 + f_shifted)
probs /= probs.sum()
leader_idx = np.random.choice(N, p=probs)
```

Secara matematis:

```text
p_i = (1 / (1 + fit_i - fit_min)) / sum_k (1 / (1 + fit_k - fit_min))
```

Interpretasi:

- Solusi terbaik memiliki probabilitas leader paling besar.
- Solusi lain tetap mungkin dipilih.
- Ini menjaga exploitation tanpa mematikan exploration.

### 10.3 Movement Rule

Update posisi:

```text
new_pos_i = pos_i + alpha * (leader_pos - pos_i) + beta * (1 - 2r)
r ~ U(0, 1)^dim
```

Makna komponen:

| Komponen | Peran |
|---|---|
| `pos_i` | posisi saat ini |
| `alpha * (leader - pos_i)` | tarikan menuju leader |
| `beta * (1 - 2r)` | noise eksplorasi simetris |
| `clip(lb, ub)` | menjaga random-key tetap di `[0, 1]` |

Interpretasi:

- `alpha` mengatur kekuatan exploitation.
- `beta` mengatur eksplorasi lokal.
- Karena random-key berada di `[0, 1]`, clipping wajib agar decoder tetap menerima prioritas valid.

### 10.4 Deterioration Reinitialisation

Jika kandidat baru memburuk signifikan:

```text
abs(new_fit - old_fit) > delta and new_fit > old_fit
```

maka agen diinisialisasi ulang:

```text
new_pos ~ U(lb, ub)
```

Interpretasi:

`delta` berfungsi sebagai ambang sensitivitas. Jika perpindahan menyebabkan penurunan kualitas yang besar, CAOA menganggap agen masuk area buruk dan melakukan restart acak.

### 10.5 Energy Depletion

Energi berkurang berdasarkan jarak perpindahan:

```text
energy_i = energy_i - gamma * ||new_pos_i - old_pos_i||
```

Jika:

```text
energy_i <= 0
```

agen diinisialisasi ulang dan energinya di-reset.

Interpretasi:

Energi mengontrol umur eksplorasi agen. Agen yang terlalu banyak bergerak dianggap kehabisan energi dan dipaksa restart agar populasi tidak terkunci pada pola lama.

### 10.6 Output CAOA

CAOA mengembalikan:

```text
gBestScore
gBest
cg_curve
avg_curve
```

Makna:

| Output | Makna |
|---|---|
| `gBestScore` | total tardiness terbaik |
| `gBest` | random-key terbaik |
| `cg_curve` | histori best score per iterasi |
| `avg_curve` | histori rata-rata fitness populasi |

Interpretasi convergence:

- `cg_curve` turun berarti ditemukan schedule lebih baik.
- `avg_curve` turun berarti populasi secara umum membaik.
- Jika `cg_curve` stagnan tetapi `avg_curve` turun, populasi mendekati solusi terbaik tetapi belum menemukan perbaikan.
- Jika keduanya stagnan, pencarian kemungkinan terjebak.

---

## 11. CAOASSR: CAOA dengan Search Space Reduction dan Knowledge Guidance

File:

```text
engine/caoassr.py
```

Fungsi:

```text
CAOA_SSR(...)
```

CAOASSR mempertahankan mekanisme CAOA, lalu menambahkan lapisan knowledge-guided search.

Masalah yang ditangani:

- Banyak random-key berbeda dapat menghasilkan schedule yang sama.
- Fitness landscape dari decoder tidak halus.
- Restart acak dapat membuang informasi elite.
- Populasi dapat terlihat beragam secara numerik tetapi tidak beragam secara schedule.

CAOASSR mencoba menjawab ini dengan:

- elite archive;
- signature schedule/machine order;
- priority knowledge dari solusi elite;
- dimensional search guidance;
- inline reduced/explore dimension;
- knowledge-guided reinitialisation.

### 11.1 Evaluation Metadata

Pada CAOA biasa, evaluasi kandidat hanya menghasilkan fitness. Pada CAOASSR, `_evaluate_candidate(...)` dapat menyimpan:

- `fitness`;
- `schedule_df`;
- `metrics`;
- `machine_order_signature`;
- metadata feasibility.

Interpretasi:

CAOASSR tidak hanya tahu nilai objektif, tetapi juga struktur schedule yang menghasilkan nilai tersebut. Informasi struktural ini dipakai untuk membangun knowledge.

### 11.2 Elite Archive

Archive menyimpan solusi terbaik, tetapi tidak semata-mata berdasarkan fitness. Ia juga menjaga variasi machine-order signature.

Tujuan:

- menghindari archive berisi duplikasi schedule;
- menyimpan beberapa pola urutan machine yang baik;
- menyediakan sample elite untuk membangun knowledge.

Secara konseptual:

```text
EliteArchive = top solutions by fitness with schedule diversity guard
```

Interpretasi:

Archive bukan hanya "best-so-far memory", tetapi juga basis pembelajaran. Jika archive terlalu homogen, knowledge yang dihasilkan bisa terlalu sempit.

### 11.3 Priority Knowledge

Fungsi:

```text
_build_operation_priority_knowledge_from_archive(...)
```

Inti mekanisme:

1. Ambil schedule dari solusi elite.
2. Ekstrak urutan operasi.
3. Ubah urutan operasi menjadi sinyal prioritas random-key.
4. Beri bobot berdasarkan kualitas fitness.
5. Hitung mean dan confidence per operasi.

Secara interpretatif:

```text
operasi yang konsisten muncul lebih awal pada elite
  -> diberi prioritas random-key lebih kecil

operasi yang posisinya stabil antar elite
  -> confidence lebih tinggi
```

Knowledge per operasi dapat dibaca sebagai:

```text
K_o = perkiraan prioritas baik untuk operasi o
Conf_o = tingkat keyakinan terhadap K_o
```

Jika signal ratio kurang dari `ssr_min_knowledge_signal_ratio`, knowledge dibuang:

```text
knowledge_signal_ratio < threshold -> no knowledge-guided reinit
```

Interpretasi:

Kode tidak memaksa knowledge dipakai jika archive belum cukup informatif. Ini mengurangi risiko guidance berbasis sinyal lemah.

### 11.4 Generate Agent dari Priority Knowledge

Fungsi:

```text
_generate_random_key_agent_from_priority_knowledge(...)
```

Mekanisme:

- Ambil prioritas operasi dari knowledge.
- Tambahkan noise.
- Noise diperkecil jika confidence tinggi.
- Campur dengan uniform random melalui `uniform_mix`.
- Clip ke `[lb, ub]`.

Secara matematis informal:

```text
x_o = K_o + epsilon_o
epsilon_o scale turun saat Conf_o naik
```

Interpretasi:

Restart tidak lagi sepenuhnya acak. Agen baru diarahkan untuk menyerupai pola elite, tetapi masih diberi noise agar tidak menjadi duplikat.

### 11.5 Dimensional Search Guidance

Fungsi:

```text
_build_dimensional_search_guidance(...)
```

Mekanisme:

1. Ambil current elites dan archive elites.
2. Hitung statistik per dimensi:

```text
elite_center_d = mean posisi elite pada dimensi d
elite_std_d    = std posisi elite pada dimensi d
elite_low_d    = min posisi elite pada dimensi d
elite_high_d   = max posisi elite pada dimensi d
```

3. Hitung korelasi posisi-fitness per dimensi.
4. Tentukan directional anchor:

```text
rho_d > 0  -> nilai lebih kecil cenderung lebih baik -> anchor = elite_low_d
rho_d <= 0 -> nilai lebih besar cenderung lebih baik -> anchor = elite_high_d
```

5. Hitung convergence strength:

```text
conv_d = 1 - clip(elite_std_d / interval_d, 0, 1)
```

6. Hitung confidence:

```text
confidence_d = 0.5 * abs(rho_d) + 0.5 * conv_d
```

7. Bentuk reduced bound:

```text
center_d = confidence_d * anchor_d + (1 - confidence_d) * elite_center_d
radius_d = max(width_scale * elite_std_d, min_width_ratio * interval_d)
reduced_lb_d = center_d - radius_d
reduced_ub_d = center_d + radius_d
```

Interpretasi:

- Jika elite berkumpul pada rentang sempit, dimensi itu dianggap punya sinyal kuat.
- Jika korelasi posisi-fitness kuat, arah perbaikan lebih jelas.
- Reduced range bukan mematikan dimensi, tetapi mempersempit sampling di dimensi tertentu.

### 11.6 Inline Search Guidance

Fungsi:

```text
_apply_inline_search_guidance(...)
```

Guidance diterapkan sebelum kandidat dievaluasi, dengan probabilitas:

```text
ssr_inline_prob
```

Dua aksi:

1. Reduced dimension:

```text
dimensi confidence tinggi -> sample dalam reduced range
```

2. Explore dimension:

```text
dimensi confidence rendah -> eksplorasi uniform atau opposition-based
```

Parameter penting:

| Parameter | Makna |
|---|---|
| `ssr_inline_confidence_threshold` | batas dimensi dianggap high confidence |
| `ssr_inline_reduced_dim_ratio` | proporsi dimensi yang direduksi |
| `ssr_inline_reduced_blend` | kekuatan blend menuju reduced sample |
| `ssr_inline_explore_dim_ratio` | proporsi dimensi low-confidence untuk eksplorasi |
| `ssr_explore_opposition_ratio` | peluang memakai opposition-based exploration |

Interpretasi:

CAOASSR tidak mereduksi seluruh ruang secara global. Ia mengubah sebagian dimensi kandidat secara inline. Ini lebih fleksibel karena sebagian dimensi diarahkan, sebagian tetap eksploratif.

### 11.7 Deterioration Handling pada CAOASSR

Jika kandidat guided memburuk:

```text
abs(new_fit - old_fit) > delta and new_fit > old_fit
```

Perilaku berbeda tergantung sumber kandidat:

- Jika kandidat memburuk karena inline guidance, posisi lama dipulihkan.
- Jika reinitialisation diizinkan dan knowledge tersedia, agen baru dibentuk dari priority knowledge.
- Jika knowledge tidak tersedia, fallback ke random reinitialisation.

Interpretasi:

Guidance diperlakukan hati-hati. Jika guidance membuat solusi lebih buruk, kode tidak selalu menghukum agen dengan restart acak; ia bisa rollback ke evaluasi lama.

### 11.8 Energy Reinitialisation pada CAOASSR

Sama seperti CAOA, energi turun berdasarkan jarak perpindahan:

```text
energy_i -= gamma * ||new_pos - old_pos||
```

Jika energi habis:

- gunakan knowledge-guided reinit jika tersedia;
- jika tidak, gunakan random reinit.

Interpretasi:

Di CAOASSR, restart menjadi mekanisme eksplorasi yang informed. Ini penting pada random-key JSSP karena restart acak bisa sangat mahal secara evaluasi.

### 11.9 Periodic RDK Check

Setiap `IT` iterasi:

```text
check_this_iter = (t + 1) % IT == 0
```

Kode memperbarui:

- machine-order signatures;
- elite archive;
- dimensional guidance;
- priority knowledge;
- summary diagnostic.

Diagnostic yang disimpan:

| Field | Makna |
|---|---|
| `rdk_checks` | jumlah evaluasi periodik RDK |
| `inline_reduced_dim_total` | total dimensi yang diarahkan ke reduced range |
| `inline_explore_dim_total` | total dimensi yang dieksplorasi |
| `inline_knowledge_reinit_total` | total restart berbasis knowledge |
| `energy_reinit_total` | total restart karena energi habis |
| `deterioration_reinit_total` | total restart karena kandidat memburuk |
| `rdk_guidance_total` | total aktivitas guidance R/D/K |
| `fe_counter` | jumlah fitness evaluation |
| `runtime_sec` | waktu runtime |

Interpretasi log:

- `R/D/K` tinggi berarti CAOASSR aktif memakai guidance.
- `KSignal` tinggi berarti archive memberi sinyal urutan operasi yang cukup konsisten.
- `KConf` tinggi berarti operasi elite relatif stabil dalam prioritasnya.
- `MachineFam` tinggi berarti populasi/archive masih menjaga variasi struktur schedule.

### 11.10 Pseudocode CAOASSR

```text
initialize population
evaluate population through decoder
initialize energy
initialize empty elite archive

for iteration t:
    compute leader probabilities from shifted fitness

    for each agent:
        choose stochastic leader
        new_pos = CAOA movement

        if dimensional guidance active:
            modify selected dimensions

        evaluate new_pos

        if new_fit worse beyond delta:
            if candidate was inline-guided:
                rollback to old candidate
            else:
                reinitialize using priority knowledge if available
                otherwise random reinitialize

        update position, fitness, metadata
        decrease energy

        if energy depleted:
            reinitialize using priority knowledge if available
            otherwise random reinitialize

    update global best

    every IT iterations:
        update elite archive
        build dimensional search guidance
        build priority knowledge
        update diagnostics

    record convergence and mean fitness

return best_score, best_position, convergence_curve, mean_curve, optional summary
```

---

## 12. GWO: Pembanding Metaheuristik

File:

```text
engine/gwo.py
```

GWO digunakan sebagai pembanding karena sama-sama bekerja pada ruang kontinu `[0, 1]^dim`.

### 12.1 Leader Hierarchy

GWO menyimpan tiga solusi terbaik:

| Leader | Makna |
|---|---|
| Alpha | solusi terbaik |
| Beta | solusi terbaik kedua |
| Delta | solusi terbaik ketiga |

Setiap iterasi, populasi dievaluasi dan hierarki diperbarui.

### 12.2 Movement Rule

Parameter eksplorasi:

```text
a = 2 - l * (2 / max_iter)
```

Untuk tiap leader:

```text
A = 2 * a * r1 - a
C = 2 * r2
D_leader = abs(C * leader_pos - pos_i)
X_leader = leader_pos - A * D_leader
```

Update final:

```text
pos_i = (X_alpha + X_beta + X_delta) / 3
```

Interpretasi:

- Saat `a` besar, `A` dapat mendorong eksplorasi jauh dari leader.
- Saat `a` mengecil, posisi makin terkonsentrasi ke sekitar leader.
- GWO tidak memakai knowledge schedule; ia hanya memanfaatkan tiga solusi terbaik pada ruang random-key.

---

## 13. Runner: Alur Eksekusi Eksperimen Single-Run

Entry point:

```text
run_insertion_caoa.py
run_insertion_caoassr.py
run_insertion_gwo.py
```

Alur umum:

```text
set np.random.seed(42)
load df_ops, df_machine_master, df_job_target
initialize TidalChecker
run FCFS baseline
ensure FCFS feasible
initialize ActiveScheduleDecoder
run optimizer
decode best_position
ensure optimized schedule feasible
save timetable, metrics, best position, convergence, debug, comparison
```

Parameter single-run:

| Parameter | CAOA | CAOASSR | GWO |
|---|---:|---:|---:|
| `N` / `pop_size` | 10 | 10 | 10 |
| `max_iter` | 100 | 100 | 100 |
| `lb`, `ub` | 0, 1 | 0, 1 | 0, 1 |
| `alpha` | 0.79 | 0.79 | - |
| `beta` | 0.08 | 0.08 | - |
| `gamma` | 0.05 | 0.05 | - |
| `delta` | 19.48 | 19.48 | - |
| `initial_energy` | 10 | 10 | - |
| `IT` | - | 10 | - |
| `elite_size` | - | 5 | - |

Parameter CAOASSR tambahan pada runner:

| Parameter | Nilai |
|---|---:|
| `ssr_elite_k` | 5 |
| `ssr_min_knowledge_signal_ratio` | 0.80 |
| `ssr_knowledge_noise_scale` | 0.12 |
| `ssr_knowledge_min_noise_scale` | 0.02 |
| `ssr_knowledge_max_confidence` | 0.85 |
| `ssr_knowledge_uniform_mix` | 0.20 |
| `ssr_inline_prob` | 0.20 |
| `ssr_inline_confidence_threshold` | 0.70 |
| `ssr_inline_reduced_dim_ratio` | 0.08 |
| `ssr_inline_reduced_blend` | 0.25 |
| `ssr_inline_explore_dim_ratio` | 0.05 |
| `ssr_explore_opposition_ratio` | 0.50 |
| `ssr_reduction_min_width` | 0.05 |
| `ssr_reduction_width_scale` | 2.0 |

Output utama:

```text
data/results/caoa/
data/results/caoassr/
data/results/gwo/
```

File yang disimpan:

| File | Makna teknis |
|---|---|
| `<alg>_optimized_timetable.csv` | schedule hasil decode |
| `<alg>_optimized_metrics.json` | objective dan feasibility |
| `<alg>_best_position.npy` | random-key terbaik |
| `<alg>_convergence_curve.npy` | histori best score |
| `<alg>_convergence_curve.json` | curve dalam JSON |
| `<alg>_voyage_debug_report.csv` | breakdown tardiness per voyage |
| `<alg>_voyage_debug_summary.json` | ringkasan tardiness voyage |
| `fcfs_baseline_timetable.csv` | schedule baseline |
| `fcfs_baseline_metrics.json` | objective baseline |
| `fcfs_vs_<alg>_voyage_comparison.csv` | delta tardiness per voyage |
| `fcfs_vs_<alg>_operation_comparison.csv` | delta start/completion/wait per operasi |

Khusus CAOASSR:

```text
caoassr_rdk_summary.json
```

---

## 14. Eksperimen Nonparametrik

File:

```text
experiments/test_nonparametric.py
```

Pipeline ini dipakai untuk klaim performa akademik karena single-run terlalu dipengaruhi random seed.

### 14.1 Controlled Initial Population

Untuk setiap seed:

```python
initial_rng = np.random.default_rng(seed)
initial_pos = initial_rng.uniform(0.0, 1.0, size=(population_size, dim))
```

Initial population yang sama diberikan ke semua algoritma:

```text
CAOA, CAOASSR, GWO menerima initial_pos yang sama untuk seed yang sama
```

Audit:

```text
initial_population_sha256
```

Interpretasi:

Desain ini membuat perbandingan berpasangan. Jika pada seed tertentu CAOASSR lebih baik dari CAOA, perbedaannya tidak berasal dari populasi awal yang berbeda.

### 14.2 Algorithm Seed

Algorithm seed dibuat deterministik:

```text
CAOA    = seed + 100000
CAOASSR = seed + 200000
GWO     = seed + 300000
```

Interpretasi:

Initial population dikontrol, tetapi proses stokastik internal tiap algoritma tetap independen dan reproducible.

### 14.3 Parameter Default Nonparametrik

| Parameter | Nilai |
|---|---:|
| `runs` | 30 |
| `seed_start` | 1 |
| `max_iter` | 250 |
| `population_size` | 15 |
| `max_FEs` | 100000 |
| `alpha` | 0.79 |
| `beta` | 0.07 |
| `gamma` | 0.06 |
| `delta` | 13.12 |
| `initial_energy` | 10 |
| `IT` CAOASSR | 10 |
| `elite_size` CAOASSR | 5 |
| `control_algorithm` | CAOASSR |

CLI contoh:

```bash
python3 experiments/test_nonparametric.py \
  --runs 30 \
  --max-iter 250 \
  --population-size 15 \
  --max-fes 100000
```

### 14.4 Statistik yang Dihitung

Friedman test:

```text
uji global nonparametrik untuk k algoritma pada blok seed yang sama
```

Average rank:

```text
rank lebih kecil -> total_tardiness lebih rendah -> lebih baik
```

Wilcoxon signed-rank:

```text
uji post-hoc berpasangan antar dua algoritma pada seed yang sama
```

Mann-Whitney U:

```text
uji distribusi independen tambahan
```

Holm correction:

```text
koreksi p-value post-hoc untuk mengontrol family-wise error
```

Vargha-Delaney A12 untuk minimasi:

```text
A12 = P(treatment < control) + 0.5 * P(treatment == control)
```

Interpretasi:

```text
A12 > 0.5 -> treatment/control yang sedang dilaporkan cenderung lebih baik
A12 < 0.5 -> lawannya cenderung lebih baik
```

Magnitude:

| `abs(A12 - 0.5)` | Magnitude |
|---:|---|
| `< 0.06` | negligible |
| `< 0.14` | small |
| `< 0.21` | medium |
| `>= 0.21` | large |

### 14.5 Output Nonparametrik

Folder:

```text
data/results/nonparametric/nonparametric_<timestamp>/
```

File utama:

| File | Isi |
|---|---|
| `raw_results.csv` | hasil tiap run algoritma |
| `raw_results_partial.csv` | checkpoint selama eksperimen berjalan |
| `paired_by_seed_results.csv` | tabel berpasangan per seed |
| `initial_population_audit.csv` | audit hash initial population |
| `descriptive_statistics.csv` | mean, std, median, min, max |
| `runtime_comparison.csv` | statistik runtime |
| `feasibility_error_report.csv` | success/error per algoritma |
| `errors.csv` | detail error jika ada |
| `pairwise_nonparametric_tests.csv` | semua pairwise test |
| `posthoc_wilcoxon_holm_control_based.csv` | post-hoc terhadap control |
| `summary.json` | ringkasan lengkap |
| `report.md` | laporan markdown |
| `convergence_analysis_by_run.csv` | analisis curve per run |
| `convergence_analysis_summary.csv` | ringkasan convergence |
| `convergence_summary/` | mean/std/all convergence curve |
| `convergence_mean_comparison.png` | plot mean convergence |
| `total_tardiness_boxplot.png` | boxplot tardiness |

---

## 15. Hasil Nonparametrik Terbaru: N=15

Artefak terbaru yang menjadi rujukan dokumen ini:

```text
data/results/nonparametric/nonparametric_20260522_103343/
```

Konfigurasi:

- Generated at `2026-05-22T12:43:02`.
- 30 run per algoritma.
- Seed 1 sampai 30.
- `max_iter = 250`.
- `population_size = 15`.
- `max_FEs = 100000`.
- Objective `minimize total_tardiness`.
- Control post-hoc `CAOASSR`.
- Initial population sama untuk semua algoritma pada seed yang sama.

Audit initial population menunjukkan:

```text
same_initial_population_for_all_algorithms = true untuk seed 1 sampai 30
```

Artinya hasil statistik dapat dibaca sebagai paired comparison yang fair. Perbedaan performa tidak berasal dari populasi awal yang berbeda.

### 15.1 Friedman Test

Friedman:

| Metric | Nilai |
|---|---:|
| n blocks | 30 |
| k algorithms | 3 |
| Statistic | 23.7066666667 |
| p-value | 0.0000071148 |
| Significant at 0.05 | true |

Average rank:

| Algorithm | Rank |
|---|---:|
| CAOASSR | 1.466667 |
| CAOA | 2.083333 |
| GWO | 2.450000 |

Interpretasi:

- Ada perbedaan performa yang signifikan antar algoritma.
- Rank lebih kecil lebih baik karena objective adalah minimasi total tardiness.
- CAOASSR memiliki average rank terbaik, diikuti CAOA, lalu GWO.

### 15.2 Descriptive Total Tardiness

| Algorithm | n | Mean | Std | Median | Min | Max | Q1 | Q3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 265.700000 | 0.987857 | 265.000000 | 265.000000 | 269.000000 | 265.000000 | 266.000000 |
| CAOASSR | 30 | 265.066667 | 0.253708 | 265.000000 | 265.000000 | 266.000000 | 265.000000 | 265.000000 |
| GWO | 30 | 267.433333 | 3.070250 | 266.000000 | 265.000000 | 276.000000 | 265.000000 | 269.000000 |

Interpretasi:

- CAOASSR memiliki mean total tardiness paling rendah.
- CAOASSR juga paling stabil, dengan standar deviasi hanya `0.253708`.
- Semua algoritma pernah mencapai nilai minimum `265`, tetapi CAOASSR hampir selalu berada di sekitar nilai minimum tersebut.
- GWO memiliki variasi paling besar dan worst-case paling buruk (`max = 276`).

### 15.3 Pairwise Nonparametric Tests

Semua pairwise test:

| Treatment | Control | Wilcoxon p | Holm adjusted p | A12 treatment better | Magnitude | Mean delta |
|---|---|---:|---:|---:|---|---:|
| CAOA | CAOASSR | 0.0009488534 | 0.0018977068 | 0.295556 | medium | 0.633333 |
| CAOA | GWO | 0.0158566026 | 0.0158566026 | 0.672222 | medium | -1.733333 |
| CAOASSR | GWO | 0.0001075995 | 0.0003227985 | 0.828889 | large | -2.366667 |

Catatan interpretasi:

- `mean delta = treatment - control`.
- Nilai negatif menguntungkan treatment karena total tardiness diminimasi.
- Untuk baris `CAOA` vs `CAOASSR`, mean delta positif berarti CAOA lebih buruk dari CAOASSR.
- Untuk baris `CAOASSR` vs `GWO`, A12 `0.828889` berarti CAOASSR memiliki stochastic superiority besar terhadap GWO.

### 15.4 Post-Hoc Control-Based

Control algorithm:

```text
CAOASSR
```

| Control | Comparator | Wilcoxon p | Holm adjusted p | Holm reject | A12 control better | Magnitude | Mean delta |
|---|---|---:|---:|---|---:|---|---:|
| CAOASSR | CAOA | 0.0009488534 | 0.0009488534 | true | 0.704444 | medium | -0.633333 |
| CAOASSR | GWO | 0.0001075995 | 0.0002151990 | true | 0.828889 | large | -2.366667 |

Interpretasi:

- CAOASSR signifikan lebih baik daripada CAOA setelah koreksi Holm.
- CAOASSR signifikan lebih baik daripada GWO setelah koreksi Holm.
- Keunggulan CAOASSR terhadap GWO lebih kuat daripada terhadap CAOA.
- Hasil ini mendukung klaim bahwa SSR/RDK memperbaiki CAOA dasar, terutama dari sisi stabilitas dan konsistensi mencapai solusi rendah.

### 15.5 Runtime

| Algorithm | n | Mean seconds | Std | Median | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 84.811115 | 7.124347 | 83.850589 | 75.921856 | 97.329432 |
| CAOASSR | 30 | 105.636987 | 9.101336 | 105.195329 | 93.126257 | 119.732863 |
| GWO | 30 | 68.115670 | 5.650803 | 67.993377 | 60.917083 | 76.602827 |

Interpretasi:

- GWO paling cepat, tetapi kualitas dan stabilitasnya paling lemah.
- CAOASSR paling lambat karena ada biaya tambahan archive, schedule metadata, priority knowledge, dimensional guidance, dan RDK diagnostics.
- Tambahan runtime CAOASSR dibanding CAOA sekitar `20.826` detik rata-rata per run.
- Trade-off utama: CAOASSR membayar runtime lebih besar untuk mean tardiness lebih rendah dan variasi hasil jauh lebih kecil.

### 15.6 Feasibility dan Error

| Algorithm | Runs | Feasible success | Infeasible/error | Success rate |
|---|---:|---:|---:|---:|
| CAOA | 30 | 30 | 0 | 1.000000 |
| CAOASSR | 30 | 30 | 0 | 1.000000 |
| GWO | 30 | 30 | 0 | 1.000000 |

Interpretasi:

- Semua run menghasilkan schedule feasible.
- Tidak ada infeasible result atau runtime error.
- Ini memperkuat klaim bahwa feasibility terutama dijaga oleh decoder dan tidal checker, bukan oleh algoritma optimizer.

### 15.7 Convergence Summary

| Algorithm | n | Mean initial best | Mean final best | Median best iteration | Mean absolute improvement | Mean relative improvement |
|---|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 317.800000 | 265.700000 | 86.000000 | 52.100000 | 0.161275 |
| CAOASSR | 30 | 318.333333 | 265.066667 | 95.000000 | 53.266667 | 0.164957 |
| GWO | 30 | 332.000000 | 267.433333 | 57.000000 | 64.566667 | 0.192073 |

Interpretasi:

- GWO terlihat cepat membaik di awal dan memiliki improvement relatif terbesar, tetapi start awalnya lebih buruk dan final mean tetap kalah.
- CAOASSR mencapai final mean terbaik meskipun median best iteration lebih lambat daripada GWO.
- CAOASSR lebih cocok dibaca sebagai algoritma yang mengorbankan kecepatan awal untuk eksploitasi stabil pada bagian akhir pencarian.

### 15.8 Kesimpulan Hasil Terbaru

Ringkasan klaim berbasis run terbaru:

- CAOASSR adalah algoritma terbaik untuk objective `total_tardiness` pada eksperimen terbaru.
- Keunggulan CAOASSR signifikan secara global melalui Friedman test.
- Keunggulan CAOASSR signifikan secara pairwise terhadap CAOA dan GWO setelah Holm correction.
- CAOASSR paling stabil, ditunjukkan oleh standar deviasi terkecil dan rentang hasil paling sempit.
- Biaya CAOASSR adalah runtime tertinggi.
- Untuk laporan akademik, gunakan artefak `nonparametric_20260522_103343` sebagai hasil utama, bukan artefak historis `20260521`.

---

## 16. Single-Run Artefak Tersimpan

Artefak single-run di `data/results/<alg>/` saat ini:

| Method | Total tardiness | Max tardiness | Late voyages | Feasible |
|---|---:|---:|---:|---|
| FCFS baseline | 3839.0 | 213.0 | 74 | true |
| CAOA | 3595.0 | 213.0 | 80 | true |
| CAOASSR | 3559.0 | 210.0 | 79 | true |
| GWO | 3481.0 | 213.0 | 78 | true |

Interpretasi hati-hati:

- Ini hanya artefak single-run terakhir yang tersimpan.
- Karena file runtime sliced top-level saat ini tidak ada, instance data yang menghasilkan angka ini harus diperlakukan sebagai historis.
- Untuk klaim performa, gunakan multi-run nonparametrik pada Bagian 15.

---

## 17. Cara Membaca Output Schedule

Kolom schedule utama:

| Kolom | Makna |
|---|---|
| `job_id`, `voyage` | identitas voyage |
| `op_seq` | urutan operasi |
| `machine_id` | machine/pelabuhan |
| `A_lj` | release aktual operasi saat decoding |
| `S_lj` | start scheduled |
| `C_lj` | completion scheduled |
| `p_lj` | durasi proses |
| `is_docking` | operasi docking atau tidak |
| `tidal_wait` | delay akibat tidal |
| `congestion_wait` | delay akibat kapasitas |

Interpretasi delay:

```text
arrival_h -> capacity_ready -> tidal_adjusted_start

congestion_wait = capacity_ready - arrival_h
tidal_wait      = tidal_adjusted_start - capacity_ready
```

Jika `congestion_wait` tinggi:

- machine bottleneck;
- kapasitas berth atau urutan prioritas menjadi penyebab utama.

Jika `tidal_wait` tinggi:

- constraint pasang surut dominan;
- operasi menunggu window feasible.

Jika tardiness tinggi tetapi wait rendah:

- target `T_j` ketat;
- voyage memang panjang;
- predecessor/sailing chain membuat completion sulit dipercepat.

---

## 18. Visualisasi Konvergensi

File:

```text
utils/plot_convergence.py
```

Mode:

- Jika ada output nonparametrik, load mean dan std convergence dari `convergence_summary/`.
- Jika tidak ada, fallback ke single-run curve pada `data/results/<alg>/`.

Plot mean convergence:

```text
x-axis = iterasi
y-axis = total tardiness terbaik
line = mean best score
shaded area = std antar run
```

Interpretasi:

- Kurva turun cepat di awal berarti eksplorasi awal efektif.
- Kurva mendatar berarti stagnasi.
- Shaded area lebar berarti performa antar seed tidak stabil.
- Algoritma yang baik idealnya turun cepat, final rendah, dan variance kecil.

Catatan workspace:

- `data/results/convergence_comparison.png` tercatat terhapus di git status.
- Plot bisa dibuat ulang dengan:

```bash
python3 utils/plot_convergence.py
```

---

## 19. Reproducibility Guide

Urutan minimum dari raw data:

```bash
python3 preprocessing/data_transformer.py
python3 preprocessing/prepare_tidal.py
python3 preprocessing/data_slicer_layer.py --region Timur --max-layers 10
python3 run_insertion_caoa.py
python3 run_insertion_caoassr.py
python3 run_insertion_gwo.py
python3 utils/plot_convergence.py
```

Membuat slice bulanan ke file runtime standar:

```bash
python3 preprocessing/data_slicer_month.py \
  --from-bulan 1 \
  --to-bulan 1 \
  --out-data-path data/processed/jssp_data_sliced.csv \
  --out-target-path data/processed/job_target_time_sliced.csv
```

Benchmark nonparametrik terbaru `N=15`:

```bash
python3 experiments/test_nonparametric.py \
  --runs 30 \
  --max-iter 250 \
  --population-size 15 \
  --max-fes 100000
```

Benchmark sensitivitas populasi historis `N=10`:

```bash
python3 experiments/test_nonparametric.py \
  --runs 30 \
  --max-iter 250 \
  --population-size 10 \
  --max-fes 100000
```

Dependency utama:

```text
numpy
pandas
matplotlib
scipy
optuna
```

Untuk laporan akademik, catat:

- dataset/slice yang digunakan;
- jumlah operasi, voyage, dan machine;
- jumlah run dan seed;
- parameter optimizer;
- `max_iter` dan `max_FEs`;
- hardware/CPU;
- versi Python;
- path artefak output.

---

## 20. Asumsi Teknis dan Batasan Model

Asumsi:

- Urutan operasi voyage sudah diketahui dari data historis.
- Optimizer tidak mengubah rute.
- Optimizer hanya mengatur prioritas antar operasi eligible.
- Sailing time dihitung deterministik dari data historis.
- Due time voyage dihitung dari arrival pertama ditambah `T_j`.
- Tidal constraint adalah hard constraint.
- Kapal tanpa aturan tidal pada machine tertentu dianggap tidak terkena constraint tersebut.

Batasan:

- Tidak ada optimasi rute alternatif.
- Tidak ada biaya bahan bakar, biaya operasional, atau bobot prioritas kapal.
- Tidak ada uncertainty cuaca, gangguan pelabuhan, atau rescheduling real-time.
- Mode `sandar` hanya mensyaratkan overlap dengan window feasible, bukan seluruh durasi sandar feasible.
- Random-key landscape tidak halus; peningkatan numerik kecil pada vektor tidak selalu berarti peningkatan schedule.
- Single-run tidak cukup untuk klaim performa.

---

## 21. Kontribusi Teknis yang Bisa Ditekankan

1. Formulasi voyage scheduling sebagai JSSP dengan release time, sailing time, machine capacity, due window, dan tidal hard constraint.
2. Random-key active schedule decoder yang memisahkan optimasi kontinu dari feasibility scheduling.
3. Integrasi tidal checker dalam slot search sehingga schedule final tetap feasible.
4. Pemisahan delay menjadi `congestion_wait` dan `tidal_wait` untuk interpretasi bottleneck.
5. CAOASSR sebagai pengembangan CAOA dengan elite archive, priority knowledge, dimensional guidance, dan informed reinitialisation.
6. Desain evaluasi paired nonparametric dengan shared initial population, Friedman test, Wilcoxon signed-rank, Holm correction, dan A12.

---

## 22. Mapping Teknis ke Bab Skripsi

| Bab | Fokus teknis |
|---|---|
| Bab 1 | problem keterlambatan voyage dan kebutuhan optimasi schedule |
| Bab 2 | JSSP, random-key representation, metaheuristik, tardiness, tidal constraint |
| Bab 3 | formulasi matematis, preprocessing, decoder, CAOA, CAOASSR, GWO, desain eksperimen |
| Bab 4 | single-run, hasil nonparametrik terbaru `N=15`, convergence, runtime, interpretasi bottleneck |
| Bab 5 | trade-off kualitas-runtime, keunggulan CAOASSR, batasan, pengembangan |
