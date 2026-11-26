"""
MapReduce engine: map tasks read input splits and write partitioned
intermediate files to disk; reduce tasks read one partition each and sum it.
"""

import glob
import os
import shutil
import zlib
from multiprocessing import Pool, cpu_count

import config as C

MR_DIR = os.path.join(C.WORK_DIR, "mapreduce")


def is_valid(platform, city, impressions, clicks, spend, conversions, revenue):
    return (
        platform in C.PLATFORMS
        and city != ""
        and spend > 0
        and revenue >= 0
        and conversions >= 0
        and clicks >= conversions
        and impressions >= clicks
    )


def input_splits(path, n):
    size = os.path.getsize(path)
    step = size // n + 1
    return [(path, i, i * step, min((i + 1) * step, size)) for i in range(n)]


def map_task(args):
    path, task_id, start, end, reducers = args
    outputs = [open(os.path.join(MR_DIR, f"map-{task_id:03d}-part-{r:03d}.txt"), "w", encoding="utf-8")
               for r in range(reducers)]
    read = 0
    with open(path, "rb") as f:
        f.seek(start)
        if start == 0:
            f.readline()
        else:
            f.seek(start - 1)
            f.readline()
        while f.tell() < end:
            line = f.readline()
            if not line:
                break
            read += 1
            fields = line.decode("utf-8").rstrip("\r\n").split(",")
            if len(fields) != len(C.COLUMNS):
                continue
            try:
                impressions, clicks = int(fields[3]), int(fields[4])
                spend, conversions, revenue = float(fields[5]), int(fields[6]), float(fields[7])
            except ValueError:
                continue
            if not all(fields) or not is_valid(fields[2], fields[10], impressions, clicks, spend, conversions, revenue):
                continue
            key = f"{fields[2]}|{fields[1]}"
            r = zlib.crc32(key.encode()) % reducers
            outputs[r].write(f"{key}\t1\t{impressions}\t{clicks}\t{spend}\t{conversions}\t{revenue}\n")
    for out in outputs:
        out.close()
    return read


def reduce_task(partition):
    totals = {}
    for name in sorted(glob.glob(os.path.join(MR_DIR, f"map-*-part-{partition:03d}.txt"))):
        with open(name, encoding="utf-8") as f:
            for line in f:
                key, *values = line.rstrip("\n").split("\t")
                acc = totals.setdefault(key, [0, 0, 0, 0.0, 0, 0.0])
                acc[0] += 1
                acc[1] += int(values[1])
                acc[2] += int(values[2])
                acc[3] += float(values[3])
                acc[4] += int(values[4])
                acc[5] += float(values[5])
    return totals


def run(path, workers=None):
    workers = workers or cpu_count()
    shutil.rmtree(MR_DIR, ignore_errors=True)
    os.makedirs(MR_DIR)
    tasks = [split + (workers,) for split in input_splits(path, workers)]
    with Pool(workers) as pool:
        total = sum(pool.map(map_task, tasks))
        partials = pool.map(reduce_task, range(workers))
    rows = []
    for part in partials:
        for key, acc in part.items():
            platform, campaign = key.split("|")
            rows.append([platform, campaign] + acc)
    shutil.rmtree(MR_DIR, ignore_errors=True)
    import pandas as pd
    agg = pd.DataFrame(rows, columns=["platform", "campaign", "records"] + C.METRICS)
    return agg.sort_values(["platform", "campaign"]).reset_index(drop=True), total
