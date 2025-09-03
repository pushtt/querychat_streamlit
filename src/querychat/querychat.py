from dataclasses import dataclass
from narwhals.typing import IntoFrame
from streamlit.runtime.state import SessionStateProxy
from querychat.datasource import DataSource
from typing import Optional, Callable, Union
from pathlib import Path
import narwhals as nw
import sys
import chevron
import chatlas
from chatlas import Turn
import os
import copy
import polars as pl
import streamlit as st


def create_system_prompt(
        data_source: DataSource,
        data_description: Optional[str]=None,
        extra_instructions: Optional[str]=None,
        prompt_template: Optional[str]=None
     ):
    if not prompt_template:
        system_prompt_path = Path(__file__).parent.parent / "prompt/system_prompt.md"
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


