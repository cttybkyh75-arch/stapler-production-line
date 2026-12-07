# Stapler Production Line MES

A desktop manufacturing simulation for a four-part stapler. The project includes a Python production backend, a Tkinter HMI, component and final quality checks, order tracking, unit genealogy, live InfluxDB storage, Grafana dashboards, and ready-to-run VS Code tasks.

## Requirements

- macOS, Windows, or Linux
- Python 3.10+ with Tkinter available
- Docker Desktop with Docker Compose
- VS Code (optional; the project also runs from a terminal)

## Start the project

1. Open `StaplerProductionLine.code-workspace` in VS Code.
2. In VS Code, choose **Terminal → Run Task → Grafana: Start services**. Docker starts InfluxDB, Prometheus, and Grafana.
3. Choose **Terminal → Run Task → Stapler MES: Start HMI**. The launcher loads `.env` when present and starts the desktop application.
4. In the HMI, configure work orders and click **START**. Use **STOP** to pause the active order and **RESET** to clear the queue, counters, reject log, and genealogy.
5. Open [Grafana](http://localhost:3000). Sign in as `admin` with the local password from `.env` (the demo default is `stapler-demo-change-me`). Open **Stapler MES - InfluxDB** for the InfluxDB dashboard or **Stapler Production MES** for the Prometheus dashboard.

InfluxDB is available at [http://localhost:8086](http://localhost:8086), Prometheus at [http://localhost:9090](http://localhost:9090), and the HMI metrics endpoint at [http://localhost:8000/metrics](http://localhost:8000/metrics). On first startup, wait briefly for Docker services to initialize before opening the dashboards. After the HMI has started, run `./verify_grafana.sh` (or **Grafana: Verify services** in VS Code) to check data-source connectivity, dashboard provisioning, Prometheus scraping, and recent InfluxDB writes.

### First-time configuration

Copy `.env.example` to `.env` before starting Docker. The example values are for a local classroom demo; replace them with your own local passwords and token, and keep `.env` private (it is ignored by Git). Docker Compose passes the same InfluxDB organization, bucket, and token to Grafana that the HMI writer uses.

```bash
cp .env.example .env
```

In VS Code, the **Stapler MES: Run CLI simulation** task runs a short console demonstration. From a terminal, use `./run_mes.sh` for the HMI, `./start_grafana.sh` to start the monitoring stack, and `./stop_grafana.sh` to stop its containers without deleting saved data.

## Production and quality flow

Each finished stapler uses a base, anvil, magazine, and top cover. The simulation makes and checks each part, buffers acceptable parts, assembles one unit, performs final QC, packages accepted units, and records the shipped unit. Defective components and finished staplers are rejected, counted, and shown with the applicable station and reason in the HMI reject log. Every shipped stapler links back to its work order and its four component records.

The HMI has **START**, **STOP**, and **RESET** controls. A runtime exception in the production worker changes the line to **Faulted**, reports the error in the HMI, and keeps the failed work order available for retry. The simulation does not connect to physical equipment.

## Live data

The HMI exposes Prometheus-format metrics at port 8000. Prometheus scrapes those metrics, while the HMI also writes a two-second snapshot of production, rejects, target, yield, and machine state to InfluxDB 2.x over its HTTP API. Grafana provisions both data sources and two dashboards automatically. The InfluxDB dashboard displays cumulative production, rejects, production by work order, and machine state.

The InfluxDB and Grafana dashboard configuration is provisioned from the files in `grafana/` and `prometheus/`. Recreating containers does not remove named volumes; use `docker compose down -v` only if you intentionally want to erase the stored monitoring data.

## Assignment requirements map

| Requirement | Project implementation |
| --- | --- |
| Product with at least four parts or stages | Base, anvil, magazine, top cover, assembly, final QC, packaging |
| Python backend and defect explanation | `prod.py`; component and assembly defects are counted and identified in the HMI |
| HMI start, stop, reset, state, and faults | `mes_hmi.py`; runtime faults are surfaced and the failed order can be retried |
| InfluxDB database and Grafana display | `metrics_server.py`, `docker-compose.yml`, and the provisioned InfluxDB dashboard |
| GitHub and Docker workflow | Git history and Docker Compose services; launch tasks are in `.vscode/tasks.json` |
| Website overview | [`docs/index.html`](docs/index.html); publish with the included GitHub Pages workflow |
| AI use disclosure | Record prompts, generated code use, corrections, and benefits in the final report appendix |
| Conclusion and limitations | Discuss the simulation scope, failure modes, and future work in the final report |

## VS Code tasks

Open `StaplerProductionLine.code-workspace`, then choose **Terminal → Run Task**:

- **Grafana: Start services**
- **Grafana: Stop services**
- **Grafana: Verify services**
- **Stapler MES: Start HMI**
- **Stapler MES: Run CLI simulation**

The HMI task detects an already-running instance rather than binding a second copy to port 8000.

## Main files

- `prod.py` — component manufacturing, assembly, quality, packaging, and CLI demo.
- `work_orders.py` — work-order recipes and saved presets.
- `mes.py` — status, counters, work-order tracking, and genealogy.
- `mes_hmi.py` — desktop operator interface and production queue.
- `metrics_server.py` — Prometheus endpoint and InfluxDB writer.
- `docker-compose.yml` — InfluxDB, Prometheus, and Grafana services.
- `verify_grafana.sh` — end-to-end Grafana, datasource, dashboard, scrape, and InfluxDB write verification.
- `grafana/dashboards/` — provisioned InfluxDB and Prometheus dashboards.
- `StaplerProductionLine.code-workspace` — named VS Code workspace and terminal settings.
- [`docs/index.html`](docs/index.html) — project website.

## Website deployment

GitHub Actions publishes the `docs/` folder whenever website changes are pushed to `main`. The project site is live at [stapler-production-line](https://cttybkyh75-arch.github.io/stapler-production-line/). If you fork this repository, enable **Settings → Pages → Build and deployment → GitHub Actions** in your fork.

## Academic note

This project adapts the supplied production-line teaching example to staplers. AI assistance was used during implementation; the final project report should disclose the tools used, representative prompts and outputs, corrections made, and benefits, as required by the assignment brief. Keep the final report in your local `outputs/` folder. Do not put it in `docs/`: that folder is published as the project website and the report contains personal student information.
