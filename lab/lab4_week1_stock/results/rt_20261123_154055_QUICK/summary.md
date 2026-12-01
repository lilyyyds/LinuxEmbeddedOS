# Lab 4 auto results — rt kernel

- Date: Mon Nov 23 03:41:59 PM EST 2026
- uname: `Linux cl2939-bmr98 6.18.57-rt7-v8+ #1 SMP PREEMPT_RT Mon Oct 19 19:15:53 EDT 2026 aarch64 GNU/Linux`
- Histogram loops: 2000, load: 20 x sort_v1, perf repeats: 1
- **QUICK RUN — pipeline check only, not lab data**

## perf (sort_v1 unsorted vs sorted)
```
--- sort_v1
 Performance counter stats for './sort_v1':
     9,402,822,704      task-clock:u                     #    0.999 CPUs utilized             
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
                78      page-faults:u                    #    8.295 /sec                      
    14,016,667,334      cycles:u                         #    1.491 GHz                       
    10,172,610,117      instructions:u                   #    0.73  insn per cycle            
   <not supported>      branches:u                                                            
       327,319,242      branch-misses:u                                                       
       9.411997831 seconds time elapsed
       9.399771000 seconds user
       0.004995000 seconds sys
--- sort_v1_sorted
 Performance counter stats for './sort_v1_sorted':
     3,182,358,181      task-clock:u                     #    0.998 CPUs utilized             
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
               111      page-faults:u                    #   34.880 /sec                      
     4,744,242,331      cycles:u                         #    1.491 GHz                       
     7,960,390,857      instructions:u                   #    1.68  insn per cycle            
   <not supported>      branches:u                                                            
           366,508      branch-misses:u                                                       
       3.189480694 seconds time elapsed
       3.181875000 seconds user
       0.001996000 seconds sys
```

## cyclictest (µs)

| condition | thread | min | avg | max | overflows (>499 µs) |
|---|---|---|---|---|---|
| check_unloaded | 0 | 4 | 5 | 26 | 0 |
| check_unloaded | 1 | 4 | 6 | 39 | 0 |
| check_unloaded | 2 | 4 | 6 | 16 | 0 |
| check_unloaded | 3 | 4 | 6 | 46 | 0 |
| hist_unloaded | 0 | 4 | 4 | 19 | 0 |
| hist_unloaded | 1 | 4 | 5 | 18 | 0 |
| hist_unloaded | 2 | 4 | 5 | 18 | 0 |
| hist_unloaded | 3 | 4 | 4 | 32 | 0 |
| hist_loaded | 0 | 7 | 12 | 58 | 0 |
| hist_loaded | 1 | 7 | 12 | 60 | 0 |
| hist_loaded | 2 | 7 | 11 | 57 | 0 |
| hist_loaded | 3 | 7 | 12 | 60 | 0 |

## CPU load during each run
- check_unloaded: avg busy: cpu0=0% cpu1=0% cpu2=0% cpu3=0%  | max temp 58.4 C | 2 samples
- hist_unloaded: avg busy: cpu0=0% cpu1=0% cpu2=0% cpu3=0%  | max temp 57.5 C | 2 samples
- hist_loaded: avg busy: cpu0=100% cpu1=100% cpu2=100% cpu3=100%  | max temp 72.1 C | 3 samples

## Files
- `hist_*.csv` → Excel histogram (latency_us vs count per thread)
- `cyclic_*.txt` raw cyclictest output, `sched_snapshots.txt` ps/chrt during runs
- `perf_*.txt` perf (with -r repeats), `perf_*_plain.txt` handout-style single run
- `../ALL_RUNS.csv` one row per result from every run on every kernel
