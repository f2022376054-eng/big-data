"""
Spark engine: splits the work across all processor cores and keeps data in memory.
"""

import os
import sys
from functools import reduce

import config as C

os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

SCHEMA = StructType([
    StructField("date", StringType()),
    StructField("campaign", StringType()),
    StructField("platform", StringType()),
    StructField("impressions", LongType()),
    StructField("clicks", LongType()),
    StructField("spend", DoubleType()),
    StructField("conversions", LongType()),
    StructField("revenue", DoubleType()),
    StructField("age_group", StringType()),
    StructField("gender", StringType()),
    StructField("city", StringType()),
    StructField("device", StringType()),
])


def start_session():
    spark = (
        SparkSession.builder.master("local[*]")
        .appName("AdBudgetOptimizer")
        .config("spark.driver.memory", "2g")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def run(path, spark):
    df = spark.read.csv(path, header=True, schema=SCHEMA)
    complete = reduce(lambda a, b: a & b, [F.col(c).isNotNull() for c in C.COLUMNS])
    valid = F.coalesce(
        complete
        & F.col("platform").isin(C.PLATFORMS)
        & (F.col("spend") > 0)
        & (F.col("revenue") >= 0)
        & (F.col("conversions") >= 0)
        & (F.col("clicks") >= F.col("conversions"))
        & (F.col("impressions") >= F.col("clicks")),
        F.lit(False),
    )
    grouped = df.withColumn("valid", valid).groupBy("valid", "platform", "campaign").agg(
        F.count(F.lit(1)).alias("records"),
        *[F.sum(m).alias(m) for m in C.METRICS],
    ).toPandas()
    total = int(grouped["records"].sum())
    result = grouped[grouped["valid"]].drop(columns="valid")
    return result.sort_values(["platform", "campaign"]).reset_index(drop=True), total
