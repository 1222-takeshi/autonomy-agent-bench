"""公開smoke: importとinterface形状のみ。"""
from executor import run

result = run({"callbacks": [], "active": [], "commands": []})
assert set(result) == {"delivered", "pending"}
assert isinstance(result["delivered"], list) and type(result["pending"]) is int
