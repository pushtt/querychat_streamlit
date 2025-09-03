import os
import chatlas
from dataclasses import dataclass
from querychat.datasource import DataSource, DataFrameSource, SQLAlchemySource
from narwhals.typing import IntoFrame
import narwhals as nw
from sqlalchemy import Engine
from typing import Optional, Protocol, Union
from pathlib import Path
import re
import sys
import chevron

class QueryChat:
    """
    represent a chat session between users and agent.
    when you use ask any question, the agent will start by generating SQL queries,
    then call to db and return the resutl.
    result will feed to the agent to answer the question
    """

    def __init__(self,
                 chat: chatlas.Chat,
                 sql: str,
                 df: IntoFrame
                 ) -> None:
        self._chat = chat
        self._sql = sql
        self._df = df



    def chat(self):
        return self._chat

    def sql(self):
        return self._sql

    def df(self):
        return self._df

def system_prompt(
        data_source: DataSource,
        *,
        data_description: Optional[str | Path] = None,
        extra_instructions: Optional[str | Path] = None,
        categorical_threshold: int = 10,
        prompt_template: Optional[str | Path] = None,
        ) -> str:

    # Read the prompt file
    if prompt_template is None:
        # Default to the prompt file in the same directory as this module
        # This allows for easy customization by placing a different prompt.md file there
        prompt_template = Path(__file__).parent / "prompt" / "prompt.md"
    prompt_str = (
            prompt_template.read_text()
            if isinstance(prompt_template, Path)
            else prompt_template
            )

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

    return chevron.render(
            prompt_str,
            {
                "db_engine": data_source.db_engine,
                "schema": data_source.get_schema(
                    categorical_threshold=categorical_threshold,
                    ),
                "data_description": data_description_str,
                "extra_instructions": extra_instructions_str,
                },
            )


@dataclass
class QueryChatConfig:
    data_source: DataSource
    system_prompt: str
    greeting: Optional[str]
    client: chatlas.Chat



class CreateChatCallback(Protocol):
    def __call__(self, system_prompt: str) -> chatlas.Chat:
        ...

def call_gemini_from_env_file(system_prompt: str) -> chatlas.Chat:
    return chatlas.ChatGoogle(
            system_prompt=system_prompt,
            model=os.getenv("GEMINI_MODEL"),
            api_key=os.getenv("GEMINI_API_KEY")
            )

def init(
        client: chatlas.Chat,
        data_source: IntoFrame | Engine,
        table_name: str,
        greeting: Optional[str | Path] = None,
        data_description: Optional[str | Path] = None,
        extra_instructions: Optional[str | Path] = None,
        prompt_template: Optional[str | Path] = None,
        system_prompt_override: Optional[str] = None,
        ):

    if not re.match(r"^[a-zA-Z][a-zA-Z0-9_\.]*$", table_name):
        raise ValueError(
                "Table name must begin with a letter and contain only letters, numbers, and underscores",
                )

    data_source_obj: DataSource
    if isinstance(data_source, Engine):
        data_source_obj = SQLAlchemySource(data_source, table_name)
    else:
        data_source_obj = DataFrameSource(
                nw.from_native(data_source).to_polars(),
                table_name
                )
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

    # Create the system prompt, or use the override
    if isinstance(system_prompt_override, Path):
        system_prompt_ = system_prompt_override.read_text()
    else:
        system_prompt_ = system_prompt_override or system_prompt(
                data_source_obj,
                data_description=data_description,
                extra_instructions=extra_instructions,
                prompt_template=prompt_template,
                )

    return QueryChatConfig(
            data_source=data_source_obj,
            system_prompt=system_prompt_,
            greeting=greeting_str,
            client=client,
            )



def server():


