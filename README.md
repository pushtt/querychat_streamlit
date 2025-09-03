This is the fork version of QueryChat by posit team.
In this version, I try to customize the datasource and functionality to fit my own needs.

# Overview
QueryChat Streamlit is a python package that allows you to query data using natural language.
Leverage LLM model, QueryChat can translate general questions to SQL queries problem and execute.
Through Streamlit interface, Querychat allow users to see the query result as well as answer follow-up questions related to datasets.


# Functionality
* Update Dashboard: when user asks to filter data, querychat will attemp to update dashboard
* Execute Query: when users request data insights, querychat will attemp to run some queries to get the data points and use them to answer the question, just like a data analyst.


# Installation
Querychat uses uv as a package management. To install uv, please visit [uv](https://docs.astral.sh/uv/guides/install-python/).
After installed uv, using the following script to install dependencies

```
uv pip install -r pyproject.toml
```

# Usage:


To run the streamlit webapp

```
streamlit run src/main.py
```
