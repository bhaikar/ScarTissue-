import json
from groq.types.chat import ChatCompletion
from app.integrations.llm_client import classify_response

def response(content, finish_reason="stop"):
    return ChatCompletion.model_validate({"id":"x","choices":[{"index":0,"finish_reason":finish_reason,"message":{"role":"assistant","content":content}}],"created":1,"model":"m","object":"chat.completion"})

def test_response_failure_kinds():
    assert classify_response(response('{"summary":"x"}'))[0] == "schema_invalid"
    assert classify_response(response("not json"))[0] == "invalid_json"
    assert classify_response(response("", "stop"))[0] == "empty_content"
    assert classify_response(response("{}", "length"))[0] == "truncated"
