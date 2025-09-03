import streamlit as st
from dotenv import load_dotenv
import polars as pl
from pathlib import Path
from querychat import init_querychat, init_querychat_config

load_dotenv()


def main():
    df = pl.read_csv("./spotify_songs.csv")
    greeting = Path(__file__).parent / "prompt/greeting.md"
    data_description = Path(__file__).parent / "prompt/data_description.md"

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

if __name__ == "__main__":
    main()

