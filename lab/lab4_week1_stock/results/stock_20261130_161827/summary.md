# Lab 4 auto results — stock kernel

- Date: Mon Nov 30 04:30:01 PM EST 2026
- uname: `Linux cl2939-bmr98 6.18.50+rpt-rpi-v8 #1 SMP PREEMPT Debian 1:6.18.50-1+rpt1 (2026-09-11) aarch64 GNU/Linux`
- Histogram loops: 300000, load: 20 x sort_v1, perf repeats: 3

## perf (sort_v1 unsorted vs sorted)
```
--- sort_v1
 Performance counter stats for './sort_v1' (3 runs):
     9,361,710,370      task-clock:u                     #    0.999 CPUs utilized               ( +-  0.01% )
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
                78      page-faults:u                    #    8.332 /sec                        ( +-  0.43% )
    14,019,614,625      cycles:u                         #    1.498 GHz                         ( +-  0.01% )
    10,172,610,258      instructions:u                   #    0.73  insn per cycle              ( +-  0.00% )
   <not supported>      branches:u                                                            
       327,721,699      branch-misses:u                                                         ( +-  0.08% )
          9.367997 +- 0.000445 seconds time elapsed  ( +-  0.00% )
--- sort_v1_sorted
 Performance counter stats for './sort_v1_sorted' (3 runs):
     4,052,577,615      task-clock:u                     #    0.999 CPUs utilized               ( +-  0.48% )
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
               110      page-faults:u                    #   27.143 /sec                        ( +-  0.30% )
     6,067,497,246      cycles:u                         #    1.497 GHz                         ( +-  0.47% )
    10,190,553,458      instructions:u                   #    1.68  insn per cycle              ( +-  0.00% )
   <not supported>      branches:u                                                            
           372,111      branch-misses:u                                                         ( +-  0.16% )
            4.0561 +- 0.0196 seconds time elapsed  ( +-  0.48% )
```

## cyclictest (µs)

| condition | thread | min | avg | max | overflows (>499 µs) |
|---|---|---|---|---|---|
| check_unloaded | 0 | 4 | 7 | 52 | 0 |
| check_unloaded | 1 | 4 | 7 | 92 | 0 |
| check_unloaded | 2 | 4 | 7 | 31 | 0 |
| check_unloaded | 3 | 4 | 7 | 58 | 0 |
| hist_unloaded | 0 | 4 | 11 | 115 | 0 |
| hist_unloaded | 1 | 4 | 10 | 60 | 0 |
| hist_unloaded | 2 | 4 | 10 | 61 | 0 |
| hist_unloaded | 3 | 4 | 11 | 65 | 0 |
| hist_loaded | 0 | 6 | 12 | 54 | 0 |
| hist_loaded | 1 | 7 | 14 | 72 | 0 |
| hist_loaded | 2 | 6 | 14 | 56 | 0 |
| hist_loaded | 3 | 5 | 11 | 70 | 0 |

## CPU load during each run
- check_unloaded: avg busy: cpu0=1% cpu1=0% cpu2=0% cpu3=1%  | max temp 59.9 C | 4 samples
- hist_unloaded: avg busy: cpu0=0% cpu1=0% cpu2=0% cpu3=0%  | max temp 57.5 C | 147 samples
- hist_loaded: avg busy: cpu0=100% cpu1=100% cpu2=100% cpu3=100%  | max temp 82.8 C | 141 samples

## Files
- `hist_*.csv` → Excel histogram (latency_us vs count per thread)
- `cyclic_*.txt` raw cyclictest output, `sched_snapshots.txt` ps/chrt during runs
- `perf_*.txt` perf (with -r repeats), `perf_*_plain.txt` handout-style single run
- `../ALL_RUNS.csv` one row per result from every run on every kernel
