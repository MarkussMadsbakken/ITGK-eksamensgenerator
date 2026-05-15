import ast
import json
import sys

data = json.loads(sys.stdin.read())
tasks = data["tasks"]

# Only top-level function definitions are reachable across tasks.
seen_functions: dict[str, int] = {}  # function name -> 1-indexed task number
progression_calls = []

for i, code in enumerate(tasks):
    try:
        tree = ast.parse(code)
    except Exception:
        continue

    # Track call counts per earlier function (deduplicated by name).
    calls_in_task: dict[str, dict] = {}  # functionName -> {definedInTaskNumber, callCount}

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn_name = node.func.id
            if fn_name in seen_functions:
                if fn_name not in calls_in_task:
                    calls_in_task[fn_name] = {
                        "definedInTaskNumber": seen_functions[fn_name],
                        "callCount": 0,
                    }
                calls_in_task[fn_name]["callCount"] += 1

    if calls_in_task:
        progression_calls.append({
            "taskNumber": i + 1,
            "callsToEarlierFunctions": [
                {
                    "functionName": fn,
                    "definedInTaskNumber": entry["definedInTaskNumber"],
                    "callCount": entry["callCount"],
                }
                for fn, entry in calls_in_task.items()
            ],
        })

    # Register only top-level functions so nested helpers are not visible to
    # later tasks (they are scoped inside their containing function).
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            seen_functions[node.name] = i + 1

result = {
    "progressionCalls": progression_calls,
    "hasProgression": len(progression_calls) > 0,
}

print(json.dumps(result))
