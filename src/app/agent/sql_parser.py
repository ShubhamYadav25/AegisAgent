import re


class SQLResponseError(ValueError):
    """Raised when the LLM response is not a valid SQL-only response."""


_SQL_FENCE_PATTERN = re.compile(
    r"\A```(?:sql)?[ \t]*\r?\n?(.*?)\r?\n?```\Z",
    re.IGNORECASE | re.DOTALL,
)

def extract_sql_response(response: str) -> str:
    if not response or not response.strip():
        raise SQLResponseError("The model returned an empty response")

    sql = response.strip()

    if sql.startswith("```"):
        # One code block must have exactly two fence markers.
        if sql.count("```") != 2:
            raise SQLResponseError(
                "The model returned multiple or invalid SQL code blocks"
            )

        match = _SQL_FENCE_PATTERN.fullmatch(sql)

        if match is None:
            raise SQLResponseError(
                "The model returned an invalid SQL code block"
            )

        sql = match.group(1).strip()

    if not re.match(r"\ASELECT\b", sql, re.IGNORECASE):
        raise SQLResponseError(
            "The model response must contain a SELECT statement only"
        )

    if not sql:
        raise SQLResponseError("The model returned an empty SQL statement")

    return sql
    if not response or not response.strip():
        raise SQLResponseError("The model returned an empty response")

    sql = response.strip()

    # Accept one complete SQL Markdown code block.
    if sql.startswith("```"):
        match = _SQL_FENCE_PATTERN.fullmatch(sql)

        if match is None:
            raise SQLResponseError(
                "The model returned an invalid SQL code block"
            )

        sql = match.group(1).strip()

    # Do not silently extract SQL from a paragraph of model-generated prose.
    if not re.match(r"\ASELECT\b", sql, re.IGNORECASE):
        raise SQLResponseError(
            "The model response must contain a SELECT statement only"
        )

    if not sql:
        raise SQLResponseError("The model returned an empty SQL statement")

    return sql