import polars as pl
from datasource import DataFrameSource


if __name__ == "__main__":
    df = pl.read_csv("./ncr_ride_bookings.csv")

    source = DataFrameSource(df, "ride_booking")


