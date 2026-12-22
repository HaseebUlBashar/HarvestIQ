
import sys
import duckdb
import polars as pl
import pandera as pa

print("Python:", sys.version)
print("DuckDB:", duckdb.__version__)
print("Polars:", pl.__version__)
print("Pandera:", pa.__version__)

print("\nHarvestIQ environment is ready!")
