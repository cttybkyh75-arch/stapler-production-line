# Stapler Production Line MES

A Python simulation of a desktop stapler manufacturing line, adapted from the supplied BallPenProductionLine MES project. It includes a visual production HMI, configurable work orders, simulated part and assembly quality checks, rejection tracking, and genealogy for every shipped stapler.

## Product and process

Each stapler is assembled from four tracked parts:

1. Base
2. Anvil
3. Magazine
4. Top cover

The simulated line makes and inspects each part, buffers accepted parts, assembles the stapler, runs final quality control, packages it, and records the shipped unit. Defect rates are configurable by the selected part variant.

## Run the desktop MES

Python 3.10 or newer is recommended. Tkinter is included with most standard Python installations. Docker Desktop with Compose is needed for the Grafana stack.

```bash
python3 mes_hmi.py
```

Use **Configure Work Orders** to set order names, quantities, and part variants. Start the queue to run orders sequentially. The HMI shows live progress, yield, rejects, the active pipeline stage, and a genealogy tree for completed units. Part recipes are stored in `wo_presets.json` after saving.

## View live metrics in Grafana

Start the HMI first so it can publish metrics at `http://localhost:8000/metrics`, then start the dashboards:

```bash
./start_grafana.sh
```

Open [http://localhost:3000](http://localhost:3000) and sign in with `admin` / `stapler-demo-change-me`. The dashboard is provisioned automatically. Stop Grafana and Prometheus with `./stop_grafana.sh`.

The launch script locates Docker Desktop’s bundled command-line tools on macOS, checks that the engine is running, and starts the stack. Prometheus scrapes the HMI metrics endpoint every two seconds.

## Run the command-line simulation

```bash
python3 prod.py
```

The command-line example produces standard and premium-rate stapler batches and prints station totals.

## Project files

- `prod.py` — product model, stations, and production-line simulation.
- `work_orders.py` — part catalog, work-order model, and saved recipes.
- `mes.py` — production counters, statuses, and traceability records.
- `mes_hmi.py` — desktop HMI and work-order queue.

This is a teaching simulation. Machine stations and quality checks are modeled in software; it does not control physical manufacturing equipment.
