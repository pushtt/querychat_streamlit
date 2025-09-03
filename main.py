from dataclasses import dataclass
import copy
import sys
from typing import Callable, ClassVar, Literal, Optional, Union
import chatlas
import duckdb
from narwhals.typing import IntoFrame
import streamlit as st
from chatlas import ChatGoogle, Turn, content_image_file
from dotenv import load_dotenv
import polars as pl
import narwhals as nw
import os
from pathlib import Path
import chevron
from streamlit.runtime.state import SessionStateProxy, WidgetCallback

load_dotenv()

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

def create_system_prompt(
        data_source: DataSource,
        data_description: Optional[str]=None,
        extra_instructions: Optional[str]=None,
        prompt_template: Optional[str]=None
     ):
    if not prompt_template:
        system_prompt_path = Path(__file__).parent / "src/prompt/system_prompt.md"
        prompt_template = system_prompt_path.read_text()

    if prompt_template.strip() == "":
        raise Exception("Not valid system prompt")

    data_description_str = (
        data_description.read_text()
        if isinstance(data_description, Path)
        else data_description
    )

    extra_instructions_str = (
        extra_instructions.read_text()
        if isinstance(extra_instructions, Path)
        else extra_instructions
    )

    return chevron.render(prompt_template, {
        "db_engine": data_source.db_engine,
        "schema": data_source.get_schema(),
        "data_description": data_description_str,
        "extra_instructions": extra_instructions_str
        })

def create_gemini_from_env(system_prompt:str):
    return chatlas.ChatGoogle(
                model=os.environ.get("GEMINI_MODEL"),
                api_key=os.environ.get("GEMINI_API_KEY"),
            )

def create_querychat_client(
    client: Optional[chatlas.Chat] = None,
) -> chatlas.Chat:

    if client is None:
        client = chatlas.ChatGoogle(
                model=os.environ.get("GEMINI_MODEL"),
                api_key=os.environ.get("GEMINI_API_KEY")
                )

    if not isinstance(client, chatlas.Chat):
        raise TypeError(
            "client must be a chatlas.Chat object or function that returns one",
        )

    return client

def create_session(session: Optional[SessionStateProxy]=None) -> SessionStateProxy:
    if session is None:
        session = st.session_state

    if "turns" not in session:
        session["turns"] = []

    if "sqls" not in session:
        session["sqls"] = [""]

    session_resolve = copy.deepcopy(session)

    return session_resolve

class QueryChat:
    def __init__(self,
                 session: Callable[[], SessionStateProxy],
                 chat: chatlas.Chat,
                 df: Callable[[], pl.DataFrame]
                 ) -> None:

        self._session = session
        self._chat = chat
        self._df = df

    def session(self):
        return self._session()

    def chat(self):
        return self._chat

    def sql(self):
        return self._session().sqls[-1]

    def df(self):
        return self._df()

@dataclass
class QueryChatConfig:
    data_source: DataSource
    system_prompt: str
    greeting: Optional[str]
    client: chatlas.Chat
    session: SessionStateProxy


def init_querychat_config(
        data_frame: IntoFrame,
        table_name: str,
        *,
        system_prompt_override: Optional[Union[str, Path]]=None,
        greeting: Optional[Union[str, Path]]=None,
        data_description: Optional[Union[str, Path]]=None,
        extra_instructions: Optional[str]=None,
        client: Optional[chatlas.Chat]=None,
        session: Optional[SessionStateProxy]=None,
        ) -> QueryChatConfig:

    resolve_client = create_querychat_client(client)
    resolve_session = create_session(session)

    # Process greeting
    if greeting is None:
        print(
            "Warning: No greeting provided; the LLM will be invoked at conversation start to generate one. "
            "For faster startup, lower cost, and determinism, please save a greeting and pass it to init().",
            file=sys.stderr,
        )

    # quality of life improvement to do the Path.read_text() for user or pass along the string
    greeting_str: str | None = (
        greeting.read_text() if isinstance(greeting, Path) else greeting
    )

    data_source_obj = DataSource(nw.from_native(data_frame).to_polars(), table_name, ":memory:")

    # Create the system prompt, or use the override
    if isinstance(data_description, Path):
        data_description_str = data_description.read_text()
    else:
        data_description_str = data_description

    # Create the system prompt, or use the override
    if isinstance(system_prompt_override, Path):
        system_prompt_str = system_prompt_override.read_text()
    else:
        system_prompt_str = system_prompt_override or create_system_prompt(
            data_source=data_source_obj,
            data_description=data_description_str,
            extra_instructions=extra_instructions
        )


    return QueryChatConfig(
        data_source=data_source_obj,
        system_prompt=system_prompt_str,
        greeting=greeting_str,
        client=resolve_client,
        session=resolve_session
    )

def init_querychat(
        querychat_config: QueryChatConfig) -> QueryChat:

    data = querychat_config.data_source
    client = querychat_config.client
    system_prompt = querychat_config.system_prompt
    session = querychat_config.session

    def get_session():
        return session

    def get_sql() -> str:
        return session.sqls[-1]

    def _format_sql_md(query: str):
        return f"```sql\n{query}\n\n```"

    def _append_sql(query):
        session.sqls.append(query)

    def _append_turn(query: str):
        session.turns.append(Turn("assistant", _format_sql_md(query)))
        st.code(_format_sql_md(query))

    def _append_output(text: str):
        st.markdown(text)

    def get_schema() -> str:
        return data.get_schema()

    def execute_query(query: str) -> pl.DataFrame:
        _append_turn(query)
        result = data.execute_query(query)
        result_md = result.head(5).to_pandas().to_markdown(index=False)

        if not result_md:
            result_md = ""
        _append_output(result_md)
        return result

    def update_dashboard(query: str=""):
        if query == "":
            data.get_data()
        else:
            _append_turn(query)
            _append_sql(query)
            data.execute_query(query)

    def filter_df() -> pl.DataFrame:
        current_query = get_sql()
        print(current_query)
        if current_query == "":
            return data.get_data()

        return data.execute_query(current_query)


    # Set up the chat object for this session
    chat = copy.deepcopy(client)
    chat.set_turns([])
    chat.system_prompt = system_prompt
    chat.register_tool(get_schema)
    chat.register_tool(update_dashboard)
    chat.register_tool(execute_query)

    return QueryChat(get_session, chat, filter_df)


def main():
    df = pl.read_csv("./spotify_songs.csv")
    greeting = Path(__file__).parent / "src/prompt/greeting.md"
    data_description = Path(__file__).parent / "src/prompt/data_description.md"

    querychat_config = init_querychat_config(df, "spotify_songs", greeting=greeting, data_description=data_description)
    querychat = init_querychat(querychat_config)
    chat = querychat.chat()
    session = querychat.session()
    turns = session.turns

    if not querychat_config.greeting:
        greeting_response = chat.stream("Please give me a friendly greeting. Include a few sample prompts in a two-level bulleted list.",)
        greeting = " ".join(str(a) for a in greeting_response)
    else:
        greeting = querychat_config.greeting


    with st.sidebar:
        container = st.container(height=500)
        container.chat_message("assistant").markdown(greeting)

        for turn in session["turns"]:
            if not turn.text:
                continue
            container.chat_message(turn.role).markdown(turn.text)

        if prompt := st.chat_input():
            container.chat_message("user").write(prompt)
            chat.set_turns(turns)
            response = chat.stream(prompt)

            with container.chat_message("assistant"):
                st.write_stream(response)

            session["turns"] = chat.get_turns()

    st.title("💬 Chatbot")
    st.data_editor(querychat.df(), on_change=querychat.sql)
    print(chat.system_prompt)

main()

