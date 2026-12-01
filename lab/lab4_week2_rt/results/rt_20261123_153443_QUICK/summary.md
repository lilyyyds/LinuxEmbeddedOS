# Lab 4 auto results — rt kernel

- Date: Mon Nov 23 03:35:58 PM EST 2026
- uname: `Linux cl2939-bmr98 6.18.57-rt7-v8+ #1 SMP PREEMPT_RT Mon Oct 19 19:15:53 EDT 2026 aarch64 GNU/Linux`
- Histogram loops: 2000, load: 20 x sort_v1, perf repeats: 1
- **QUICK RUN — pipeline check only, not lab data**

## perf (sort_v1 unsorted vs sorted)
```
--- sort_v1
 Performance counter stats for './sort_v1':
     9,403,911,264      task-clock:u                     #    0.999 CPUs utilized             
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
                78      page-faults:u                    #    8.294 /sec                      
    14,030,326,722      cycles:u                         #    1.492 GHz                       
    10,172,610,086      instructions:u                   #    0.73  insn per cycle            
   <not supported>      branches:u                                                            
       327,589,264      branch-misses:u                                                       
       9.416581282 seconds time elapsed
       9.402038000 seconds user
       0.002996000 seconds sys
--- sort_v1_sorted
 Performance counter stats for './sort_v1_sorted':
     4,067,844,392      task-clock:u                     #    0.999 CPUs utilized             
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
               111      page-faults:u                    #   27.287 /sec                      
     6,068,369,773      cycles:u                         #    1.492 GHz                       
    10,190,553,301      instructions:u                   #    1.68  insn per cycle            
   <not supported>      branches:u                                                            
           374,805      branch-misses:u                                                       
       4.073895063 seconds time elapsed
       4.067267000 seconds user
       0.001998000 seconds sys
```

## cyclictest (µs)

| condition | thread | min | avg | max | overflows (>499 µs) |
|---|---|---|---|---|---|
| check_unloaded | 0 | 4 | 5 | 21 | 0 |
| check_unloaded | 1 | 4 | 6 | 72 | 0 |
| check_unloaded | 2 | 4 | 4 | 24 | 0 |
| check_unloaded | 3 | 4 | 6 | 62 | 0 |
| hist_unloaded | 0 | 4 | 5 | 20 | 0 |
| hist_unloaded | 1 | 4 | 4 | 20 | 0 |
| hist_unloaded | 2 | 4 | 5 | 28 | 0 |
| hist_unloaded | 3 | 4 | 5 | 16 | 0 |
| hist_loaded | 0 | 7 | 11 | 65 | 0 |
| hist_loaded | 1 | 7 | 13 | 63 | 0 |
| hist_loaded | 2 | 7 | 13 | 59 | 0 |
| hist_loaded | 3 | 7 | 11 | 55 | 0 |

## CPU load during each run
- check_unloaded: avg busy: cpu0=0% cpu1=0% cpu2=0% cpu3=0%  | max temp 59.4 C | 2 samples
- hist_unloaded: avg busy: cpu0=0% cpu1=0% cpu2=0% cpu3=0%  | max temp 58.4 C | 2 samples
- hist_loaded: avg busy: cpu0=100% cpu1=100% cpu2=100% cpu3=100%  | max temp 71.6 C | 2 samples

## Files
- `hist_*.csv` → Excel histogram (latency_us vs count per thread)
- `cyclic_*.txt` raw cyclictest output, `sched_snapshots.txt` ps/chrt during runs
- `perf_*.txt` perf (with -r repeats), `perf_*_plain.txt` handout-style single run
- `../ALL_RUNS.csv` one row per result from every run on every kernel
