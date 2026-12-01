# Lab 4 auto results — rt kernel

- Date: Mon Nov 30 03:24:51 PM EST 2026
- uname: `Linux cl2939-bmr98 6.18.57-rt7-v8+ #1 SMP PREEMPT_RT Mon Oct 19 19:15:53 EDT 2026 aarch64 GNU/Linux`
- Histogram loops: 2000, load: 20 x sort_v1, perf repeats: 1
- **QUICK RUN — pipeline check only, not lab data**

## perf (sort_v1 unsorted vs sorted)
```
--- sort_v1
 Performance counter stats for './sort_v1':
     9,456,872,365      task-clock:u                     #    0.996 CPUs utilized             
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
                80      page-faults:u                    #    8.459 /sec                      
    14,039,251,778      cycles:u                         #    1.485 GHz                       
    10,172,610,105      instructions:u                   #    0.72  insn per cycle            
   <not supported>      branches:u                                                            
       327,579,463      branch-misses:u                                                       
       9.493845130 seconds time elapsed
       9.450837000 seconds user
       0.001991000 seconds sys
--- sort_v1_sorted
 Performance counter stats for './sort_v1_sorted':
     4,093,067,713      task-clock:u                     #    0.996 CPUs utilized             
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
               111      page-faults:u                    #   27.119 /sec                      
     6,076,538,709      cycles:u                         #    1.485 GHz                       
    10,190,553,297      instructions:u                   #    1.68  insn per cycle            
   <not supported>      branches:u                                                            
           373,666      branch-misses:u                                                       
       4.107885936 seconds time elapsed
       4.089254000 seconds user
       0.002987000 seconds sys
```

## cyclictest (µs)

| condition | thread | min | avg | max | overflows (>499 µs) |
|---|---|---|---|---|---|
| check_unloaded | 0 | 4 | 6 | 87 | 0 |
| check_unloaded | 1 | 4 | 7 | 50 | 0 |
| check_unloaded | 2 | 4 | 6 | 58 | 0 |
| check_unloaded | 3 | 4 | 7 | 66 | 0 |
| hist_unloaded | 0 | 4 | 7 | 128 | 0 |
| hist_unloaded | 1 | 4 | 7 | 94 | 0 |
| hist_unloaded | 2 | 4 | 7 | 172 | 0 |
| hist_unloaded | 3 | 4 | 7 | 109 | 0 |
| hist_loaded | 0 | 7 | 16 | 194 | 0 |
| hist_loaded | 1 | 7 | 16 | 225 | 0 |
| hist_loaded | 2 | 7 | 15 | 212 | 0 |
| hist_loaded | 3 | 7 | 17 | 234 | 0 |

## CPU load during each run
- check_unloaded: avg busy: cpu0=4% cpu1=4% cpu2=4% cpu3=2%  | max temp 58.9 C | 2 samples
- hist_unloaded: avg busy: cpu0=4% cpu1=6% cpu2=4% cpu3=4%  | max temp 58.4 C | 2 samples
- hist_loaded: avg busy: cpu0=100% cpu1=100% cpu2=100% cpu3=100%  | max temp 72.1 C | 2 samples

## Files
- `hist_*.csv` → Excel histogram (latency_us vs count per thread)
- `cyclic_*.txt` raw cyclictest output, `sched_snapshots.txt` ps/chrt during runs
- `perf_*.txt` perf (with -r repeats), `perf_*_plain.txt` handout-style single run
- `../ALL_RUNS.csv` one row per result from every run on every kernel
