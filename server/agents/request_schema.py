"""上下文预算与运行取证共用的工具定义序列化。"""
from pathlib import Path
from typing import Any, Iterable


def jsonable(value: Any) -> Any:
    """把 LangChain/Pydantic 对象转换为可持久化的 JSON 值。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(item) for item in value]
    for method_name in ("model_dump", "dict"):
        method = getattr(value, method_name, None)
        if callable(method):
            try:
                dumped = method()
            except Exception:
                continue
            return jsonable(dumped)
    try:
        return jsonable(vars(value))
    except Exception:
        return str(value)


def _tool_schema(tool: Any) -> dict[str, Any]:
    """优先使用 LangChain 的 OpenAI function schema 转换器。"""
    try:
        from langchain_core.utils.function_calling import convert_to_openai_tool

        result = convert_to_openai_tool(tool)
        if isinstance(result, dict):
            return jsonable(result)
    except Exception:
        pass

    if isinstance(tool, dict):
        return jsonable(tool)

    name = str(getattr(tool, "name", "") or "")
    description = str(getattr(tool, "description", "") or "")
    schema_model = getattr(tool, "args_schema", None)
    parameters: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
    for method_name in ("model_json_schema", "schema"):
        method = getattr(schema_model, method_name, None)
        if callable(method):
            try:
                candidate = method()
            except Exception:
                continue
            if isinstance(candidate, dict):
                parameters = candidate
                break
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": jsonable(parameters),
        },
    }


def serialize_tools(tools: Iterable[Any]) -> list[dict[str, Any]]:
    return [_tool_schema(tool) for tool in tools]
