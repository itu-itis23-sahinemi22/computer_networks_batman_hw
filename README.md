# batman_hw – BLG422E Homework (B.A.T.M.A.N. IV in OMNeT++/INET)

Tested with OMNeT++ 6.4.0 and INET 4.7.0.

Group members: Emir Şahin, Deniz Kültür (group no: 47)

## Layout

```
src/batman/Batman.ned            routing module (parameters, signals, statistics)
src/batman/BatmanRouter.ned      AdhocHost + batman submodule (like INET's AodvRouter)
src/batman/BatmanPacket.msg      OGM chunk + delayed-send self message
src/batman/Batman.h / .cc        protocol implementation
src/batman/ControlOverheadMeter  network-level routing-overhead counter (all protocols)
src/batman/RouteChangeMeter      network-level route change counter (all protocols)
src/batman/ForwardMeter          records numForwarded of every node as a scalar
simulations/BatmanNetworks.ned   Q1_Chain, Q1_Diamond, Q1_Grid, Q2_Gateway, Q2_Asymmetric, Q3_Mesh
simulations/omnetpp.ini          all configurations
scripts/                         run, export, analysis and plot scripts
report/figures                   generated plots, tables and Qtenv screenshots
report/main.tex, sections/       report sources (IEEE journal template), see report/README.md
```

## Import into the IDE

1. File > Import > Existing Projects into Workspace, select this folder.
2. Project Properties > Project References: tick `inet` (or your INET project name).
3. Project > Build Project.
4. Run `simulations/omnetpp.ini`, choose a configuration.

## Command line

```
cd src && opp_makemake -f --deep -O out -o batman_hw -KINET_PROJ=<path-to-inet> \
    -DINET_IMPORT -I'$(INET_PROJ)/src' -L'$(INET_PROJ)/src' -l'INET$(D)' --make-so && make
cd ../simulations
opp_run -u Cmdenv -l ../src/batman_hw -l <path-to-inet>/src/INET \
    -n .:../src:<path-to-inet>/src/inet -c Q1_Chain -r 0
```

## Reproduce the results

Run these from the repository root in the OMNeT++ shell, after a release build. `INET_ROOT` is the absolute path of INET.
The analysis needs Python 3 with numpy, pandas, scipy and matplotlib. The full sweeps take several hours.

`scripts/pipeline.sh -c <Config>` runs all seeds, exports the results to `simulations/results/csv/` and writes the
plots to `report/figures/`. Add `-r 0` to try a single run first.

| Configuration | Runs | Command |
|---|---:|---|
| `Q1_Chain` | 30 | `scripts/pipeline.sh -c Q1_Chain --vectors` |
| `Q1_Diamond` | 10 | see below, needs the detail log |
| `Q1_Grid` | 90 | `scripts/pipeline.sh -c Q1_Grid --vectors` |
| `Q2_Gateway` | 10 | see below, needs the detail log |
| `Q2_Asymmetric` | 20 | see below, needs the detail log |
| `Q3_Density` | 120 | `scripts/pipeline.sh -c Q3_Density` |
| `Q3_Mobility` | 120 | `scripts/pipeline.sh -c Q3_Mobility` |
| `Q3_FailureBaseline`, `Q3_Failure` | 90 + 90 | see below |
| `Q3_OgmInterval` | 40 | `scripts/pipeline.sh -c Q3_OgmInterval` |
| `Q3_OgmSpeed` | 120 | see below, its plots also use `Q3_OgmInterval` |

`Q1_Diamond`, `Q2_Gateway` and `Q2_Asymmetric`: the tables are built from the log.

```
LOG="--cmdenv-express-mode=false --cmdenv-redirect-output=true --**.batman.cmdenv-log-level=detail --**.cmdenv-log-level=off"
scripts/run.sh -c Q1_Diamond -- $LOG
scripts/pipeline.sh -c Q1_Diamond --skip-run
python3 scripts/q1_diamond.py
scripts/run.sh -c Q2_Gateway -- $LOG
scripts/export.sh Q2_Gateway --vectors \
    -f 'name=~"rtt:vector" OR name=~"pingTxSeq:vector" OR name=~"pingRxSeq:vector" OR name=~"controlBytesSent:vector" OR name=~"originatorCount:vector" OR name=~"routeChanged:vector"'
python3 scripts/q2_gateway.py
scripts/run.sh -c Q2_Asymmetric -- $LOG
python3 scripts/q2_asymmetric.py
```

`Q3_Failure`: `busiest_relay.py` prints the relay list that is already set in `omnetpp.ini`.

```
scripts/run.sh -c Q3_FailureBaseline
scripts/export.sh Q3_FailureBaseline --vectors
python3 scripts/busiest_relay.py
scripts/run.sh -c Q3_Failure
scripts/export.sh Q3_Failure --vectors
python3 scripts/analyze_config.py -c Q3_Failure \
    --baseline-vectors simulations/results/csv/Q3_FailureBaseline_vectors.csv
```

`Q3_OgmSpeed`:

```
scripts/run.sh -c Q3_OgmInterval
scripts/run.sh -c Q3_OgmSpeed
scripts/export.sh Q3_OgmSpeed --glob 'Q3_Ogm*'
python3 scripts/analyze_config.py -c Q3_OgmSpeed
```

`python3 scripts/test_metrics.py` tests the metric code.
