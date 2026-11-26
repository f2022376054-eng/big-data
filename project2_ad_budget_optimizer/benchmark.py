"""
Runs the same cleaning + KPI aggregation with Pandas, MapReduce and Spark on
every generated dataset, measures run time and peak memory, and checks that
all three engines produce identical KPI results.

Each run happens in its own process so memory is measured fairly; the memory
figure includes child processes (MapReduce workers, the Spark JVM).

Usage:
    python benchmark.py                     all engines, all generated sizes
    python benchmark.py 10k 1m              selected sizes
"""

import json
import os
import subprocess
import sys
import threading
import time

import config as C

ENGINES = ["pandas", "mapreduce", "spark"]
ENGINE_LABELS = {"pandas": "Pandas", "mapreduce": "MapReduce", "spark": "Spark"}
ENGINE_COLORS = {"pandas": "#2a78d6", "mapreduce": "#8a8984", "spark": "#f0a73a"}
TIMEOUT_SECONDS = 3600


def run_single(engine, name):
    path = C.dataset_path(name)
    startup = 0.0
    if engine == "pandas":
        from engines import pandas_engine
        start = time.perf_counter()
        agg, total = pandas_engine.run(path)
    elif engine == "mapreduce":
        from engines import mapreduce_engine
        start = time.perf_counter()
        agg, total = mapreduce_engine.run(path)
    else:
        from engines import spark_engine
        t0 = time.perf_counter()
        spark = spark_engine.start_session()
        startup = time.perf_counter() - t0
        start = time.perf_counter()
        agg, total = spark_engine.run(path, spark)
    seconds = time.perf_counter() - start
    out = os.path.join(C.WORK_DIR, f"agg_{engine}_{name}.csv")
    agg.to_csv(out, index=False)
    print(json.dumps({"seconds": seconds, "startup": startup, "total": int(total),
                      "kept": int(agg["records"].sum()), "output": out}))
    if engine == "spark":
        spark.stop()


def tree_rss(proc):
    import psutil
    total = 0
    try:
        procs = [proc] + proc.children(recursive=True)
    except psutil.NoSuchProcess:
        return 0
    for p in procs:
        try:
            total += p.memory_info().rss
        except psutil.NoSuchProcess:
            pass
    return total


def measure(engine, name):
    import psutil
    cmd = [sys.executable, os.path.abspath(__file__), "--single", engine, name]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=C.BASE_DIR)
    ps = psutil.Process(proc.pid)
    peak = [0]
    done = threading.Event()

    def sample():
        while not done.is_set():
            peak[0] = max(peak[0], tree_rss(ps))
            time.sleep(0.05)

    watcher = threading.Thread(target=sample, daemon=True)
    watcher.start()
    wall_start = time.perf_counter()
    try:
        stdout, _ = proc.communicate(timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, _ = proc.communicate()
    wall = time.perf_counter() - wall_start
    done.set()
    watcher.join()
    lines = [l for l in stdout.splitlines() if l.startswith("{")]
    if proc.returncode != 0 or not lines:
        return {"engine": engine, "dataset": name, "status": "failed", "wall_seconds": wall,
                "peak_memory_mb": peak[0] / 1024 ** 2}
    result = json.loads(lines[-1])
    return {
        "engine": engine, "dataset": name, "records": C.DATASET_SIZES[name], "status": "ok",
        "processing_seconds": result["seconds"], "startup_seconds": result["startup"],
        "wall_seconds": wall, "peak_memory_mb": peak[0] / 1024 ** 2,
        "records_read": result["total"], "records_kept": result["kept"], "output": result["output"],
    }


def check_identical(results):
    import pandas as pd
    from kpis import rounded_kpis
    rows = []
    for name in results["dataset"].unique():
        subset = results[(results["dataset"] == name) & (results["status"] == "ok")]
        tables = {r["engine"]: rounded_kpis(pd.read_csv(r["output"])) for _, r in subset.iterrows()}
        if "pandas" not in tables:
            continue
        for engine, table in tables.items():
            diff = (table - tables["pandas"]).abs().to_numpy().max()
            rows.append({"dataset": name, "engine": engine, "max_kpi_difference": diff, "identical": diff < 1e-6})
    return pd.DataFrame(rows)


def make_charts(results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    plt.rcParams["font.family"] = "DejaVu Sans"
    ok = results[results["status"] == "ok"]
    sizes = [s for s in C.DATASET_SIZES if s in set(ok["dataset"])]
    for column, title, ylabel, fname in (
        ("processing_seconds", "Processing time by engine", "Seconds (log scale)", "09_engine_runtime.png"),
        ("peak_memory_mb", "Peak memory by engine", "MB (log scale)", "10_engine_memory.png"),
    ):
        fig, ax = plt.subplots(figsize=(8, 4))
        width = 0.26
        for i, engine in enumerate(ENGINES):
            data = ok[ok["engine"] == engine].set_index("dataset").reindex(sizes)[column]
            xs = [j + (i - 1) * width for j in range(len(sizes))]
            bars = ax.bar(xs, data.values, width=width, color=ENGINE_COLORS[engine], label=ENGINE_LABELS[engine])
            for bar, value in zip(bars, data.values):
                if pd.notna(value):
                    ax.text(bar.get_x() + bar.get_width() / 2, value, f"{value:,.1f}" if value < 100 else f"{value:,.0f}",
                            ha="center", va="bottom", fontsize=7, color="#52514e")
        ax.set_yscale("log")
        ax.set_xticks(range(len(sizes)), [f"{C.DATASET_SIZES[s]:,}" for s in sizes])
        ax.yaxis.grid(True, color="#e4e3df", linewidth=0.8)
        ax.legend(frameon=False, fontsize=8)
        ax.set_title(title, fontsize=12, fontweight="bold", color="#0b0b0b", loc="left", pad=12)
        ax.set_xlabel("Records", fontsize=9, color="#52514e")
        ax.set_ylabel(ylabel, fontsize=9, color="#52514e")
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors="#52514e", labelsize=9, length=0)
        fig.savefig(os.path.join(C.CHART_DIR, fname), dpi=200, bbox_inches="tight", facecolor="white")
        plt.close(fig)


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--single":
        run_single(sys.argv[2], sys.argv[3])
        return
    os.makedirs(C.WORK_DIR, exist_ok=True)
    os.makedirs(C.RESULTS_DIR, exist_ok=True)
    os.makedirs(C.CHART_DIR, exist_ok=True)
    names = sys.argv[1:] or [n for n in C.DATASET_SIZES if os.path.exists(C.dataset_path(n))]
    rows = []
    for name in names:
        for engine in ENGINES:
            print(f"  {ENGINE_LABELS[engine]:<10} {name:>4} ...", end=" ", flush=True)
            r = measure(engine, name)
            rows.append(r)
            if r["status"] == "ok":
                print(f"{r['processing_seconds']:8.2f} s   peak {r['peak_memory_mb']:8.0f} MB")
            else:
                print("failed")
    import pandas as pd
    results = pd.DataFrame(rows)
    identical = check_identical(results)
    results.drop(columns=["output"], errors="ignore").to_csv(
        os.path.join(C.RESULTS_DIR, "benchmark.csv"), index=False, encoding="utf-8-sig")
    identical.to_csv(os.path.join(C.RESULTS_DIR, "engine_consistency.csv"), index=False, encoding="utf-8-sig")
    make_charts(results)
    print("\nKPI results identical across engines:", bool(identical["identical"].all()))


if __name__ == "__main__":
    main()
