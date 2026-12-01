# Lab 4 auto results — rt kernel

- Date: Mon Nov 30 03:38:59 PM EST 2026
- uname: `Linux cl2939-bmr98 6.18.57-rt7-v8+ #1 SMP PREEMPT_RT Mon Oct 19 19:15:53 EDT 2026 aarch64 GNU/Linux`
- Histogram loops: 300000, load: 20 x sort_v1, perf repeats: 3

## perf (sort_v1 unsorted vs sorted)
```
--- sort_v1
 Performance counter stats for './sort_v1' (3 runs):
     9,462,253,870      task-clock:u                     #    0.996 CPUs utilized               ( +-  0.01% )
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
                79      page-faults:u                    #    8.349 /sec                        ( +-  0.42% )
    14,042,424,781      cycles:u                         #    1.484 GHz                         ( +-  0.02% )
    10,172,610,100      instructions:u                   #    0.72  insn per cycle              ( +-  0.00% )
   <not supported>      branches:u                                                            
       327,669,237      branch-misses:u                                                         ( +-  0.01% )
           9.49977 +- 0.00154 seconds time elapsed  ( +-  0.02% )
--- sort_v1_sorted
 Performance counter stats for './sort_v1_sorted' (3 runs):
     4,092,009,490      task-clock:u                     #    0.996 CPUs utilized               ( +-  0.08% )
                 0      context-switches:u               #    0.000 /sec                      
                 0      cpu-migrations:u                 #    0.000 /sec                      
               111      page-faults:u                    #   27.126 /sec                        ( +-  0.30% )
     6,072,644,738      cycles:u                         #    1.484 GHz                         ( +-  0.07% )
    10,190,553,317      instructions:u                   #    1.68  insn per cycle              ( +-  0.00% )
   <not supported>      branches:u                                                            
           372,403      branch-misses:u                                                         ( +-  0.48% )
           4.10772 +- 0.00336 seconds time elapsed  ( +-  0.08% )
```

## cyclictest (µs)

| condition | thread | min | avg | max | overflows (>499 µs) |
|---|---|---|---|---|---|
| check_unloaded | 0 | 4 | 7 | 200 | 0 |
| check_unloaded | 1 | 4 | 7 | 133 | 0 |
| check_unloaded | 2 | 4 | 7 | 107 | 0 |
| check_unloaded | 3 | 4 | 7 | 142 | 0 |
| hist_unloaded | 0 | 4 | 13 | 218 | 0 |
| hist_unloaded | 1 | 4 | 12 | 210 | 0 |
| hist_unloaded | 2 | 4 | 12 | 230 | 0 |
| hist_unloaded | 3 | 4 | 13 | 288 | 0 |
| hist_loaded | 0 | 6 | 11 | 256 | 0 |
| hist_loaded | 1 | 6 | 14 | 262 | 0 |
| hist_loaded | 2 | 6 | 11 | 215 | 0 |
| hist_loaded | 3 | 6 | 12 | 247 | 0 |

## CPU load during each run
- check_unloaded: avg busy: cpu0=4% cpu1=4% cpu2=6% cpu3=3%  | max temp 62.3 C | 4 samples
- hist_unloaded: avg busy: cpu0=6% cpu1=6% cpu2=6% cpu3=6%  | max temp 61.3 C | 147 samples
- hist_loaded: avg busy: cpu0=100% cpu1=100% cpu2=100% cpu3=100%  | max temp 83.8 C | 141 samples

## Files
- `hist_*.csv` → Excel histogram (latency_us vs count per thread)
- `cyclic_*.txt` raw cyclictest output, `sched_snapshots.txt` ps/chrt during runs
- `perf_*.txt` perf (with -r repeats), `perf_*_plain.txt` handout-style single run
- `../ALL_RUNS.csv` one row per result from every run on every kernel
