from typing import ClassVar, Literal, Protocol, Union
import duckdb
import narwhals as nw
import polars as pl

class DataSource:
    db_engine: ClassVar[str] = "DuckDB"

    def __init__(self,
                 df: pl.DataFrame,
                 table_name: str,
                 database: Literal[":memory:", ":default:"] = ":memory:") -> None:

        self._conn = duckdb.connect(database)
        self._df = df
        self._table_name = table_name
        self._conn.register(table_name, df)

    def get_schema(self, *, categorical_threshold: int = 30) -> str:
        native_df = nw.from_native(self._df)

        schema = [f"Table: {self._table_name}", "Columns:"]

        for column in native_df.columns:
            dtype = native_df[column].dtype
            if dtype.is_integer():
                sql_type = "BIGINT"

            elif dtype.is_float() or dtype.is_decimal() or dtype.is_numeric():
                sql_type = "DOUBLE"

            elif dtype == nw.Datetime:
                sql_type = "TIMESTAMP"

            elif dtype == nw.Date:
                sql_type = "DATE"

            elif dtype == nw.Boolean:
                sql_type = "BOOLEAN"

            else:
                sql_type = "VARCHAR"

            column_info = [f"- {column} ({sql_type})"]

            # For TEXT columns, check if they're categorical
            if sql_type == "VARCHAR":
                unique_values = native_df[column].drop_nulls().unique()
                if unique_values.len() <= categorical_threshold:
                    categories = unique_values.to_list()
                    categories_str = ", ".join([f"'{c}'" for c in categories])
                    column_info.append(f"  Categorical values: {categories_str}")

            # For date and numeric columns, include range
            elif sql_type in ["BIGINT", "DOUBLE", "DATE", "TIMESTAMP"]:
                rng = native_df[column].min(), native_df[column].max()
                if rng[0] is None and rng[1] is None:
                    column_info.append("  Range: NULL to NULL")
                else:
                    column_info.append(f"  Range: {rng[0]} to {rng[1]}")

            schema.extend(column_info)

        return "\n".join(schema)


    def execute_query(self, query: str) -> pl.DataFrame:
        return self._conn.execute(query).pl()

    def get_data(self) -> pl.DataFrame:
        return self._df.clone()

