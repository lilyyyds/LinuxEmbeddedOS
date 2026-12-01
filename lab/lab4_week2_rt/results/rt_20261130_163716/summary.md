# Lab 4 auto results — rt kernel

- Date: Mon Nov 30 04:48:51 PM EST 2026
- uname: `Linux cl2939-bmr98 6.18.57-rt7-v8+ #1 SMP PREEMPT_RT Mon Oct 19 19:15:53 EDT 2026 aarch64 GNU/Linux`
- Histogram loops: 300000, load: 20 x sort_v1, perf repeats: 3

## perf (sort_v1 unsorted vs sorted)
```
--- sort_v1
 Performance counter stats for './sort_v1' (3 runs):
     9,401,162,379      task-clock:u                     #    0.999 CPUs utilized               ( +-  0.01% )
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
                79      page-faults:u                    #    8.403 /sec                        ( +-  0.42% )
    14,026,286,555      cycles:u                         #    1.492 GHz                         ( +-  0.01% )
    10,172,610,099      instructions:u                   #    0.73  insn per cycle              ( +-  0.00% )
   <not supported>      branches:u                                                            
       327,623,528      branch-misses:u                                                         ( +-  0.02% )
           9.41257 +- 0.00162 seconds time elapsed  ( +-  0.02% )
--- sort_v1_sorted
 Performance counter stats for './sort_v1_sorted' (3 runs):
     4,051,836,498      task-clock:u                     #    0.998 CPUs utilized               ( +-  0.21% )
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
               110      page-faults:u                    #   27.148 /sec                        ( +-  0.61% )
     6,044,603,754      cycles:u                         #    1.492 GHz                         ( +-  0.21% )
    10,190,553,320      instructions:u                   #    1.69  insn per cycle              ( +-  0.00% )
   <not supported>      branches:u                                                            
           373,543      branch-misses:u                                                         ( +-  0.31% )
           4.05826 +- 0.00892 seconds time elapsed  ( +-  0.22% )
```

## cyclictest (µs)

| condition | thread | min | avg | max | overflows (>499 µs) |
|---|---|---|---|---|---|
| check_unloaded | 0 | 4 | 12 | 66 | 0 |
| check_unloaded | 1 | 4 | 8 | 58 | 0 |
| check_unloaded | 2 | 4 | 7 | 37 | 0 |
| check_unloaded | 3 | 4 | 7 | 47 | 0 |
| hist_unloaded | 0 | 4 | 12 | 63 | 0 |
| hist_unloaded | 1 | 4 | 10 | 86 | 0 |
| hist_unloaded | 2 | 4 | 11 | 57 | 0 |
| hist_unloaded | 3 | 4 | 12 | 65 | 0 |
| hist_loaded | 0 | 6 | 11 | 45 | 0 |
| hist_loaded | 1 | 6 | 11 | 48 | 0 |
| hist_loaded | 2 | 6 | 9 | 42 | 0 |
| hist_loaded | 3 | 6 | 11 | 89 | 0 |

## CPU load during each run
- check_unloaded: avg busy: cpu0=2% cpu1=33% cpu2=0% cpu3=0%  | max temp 62.3 C | 4 samples
- hist_unloaded: avg busy: cpu0=0% cpu1=1% cpu2=1% cpu3=0%  | max temp 60.9 C | 147 samples
- hist_loaded: avg busy: cpu0=100% cpu1=100% cpu2=100% cpu3=100%  | max temp 84.2 C | 141 samples

## Files
- `hist_*.csv` → Excel histogram (latency_us vs count per thread)
- `cyclic_*.txt` raw cyclictest output, `sched_snapshots.txt` ps/chrt during runs
- `perf_*.txt` perf (with -r repeats), `perf_*_plain.txt` handout-style single run
- `../ALL_RUNS.csv` one row per result from every run on every kernel
