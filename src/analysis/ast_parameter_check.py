import ast, json, sys

data = json.loads(sys.stdin.read())
tasks = data["tasks"]

MAX_PARAMS = 5
violations = []
all_param_counts = []

for i, code in enumerate(tasks):
    try:
        tree = ast.parse(code)
    except Exception as e:
        continue

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            param_count = len(node.args.args)
            all_param_counts.append(param_count)
            if param_count > MAX_PARAMS:
                violations.append({
                    "taskNumber": i + 1,
                    "functionName": node.name,
                    "paramCount": param_count,
                    "lineno": node.lineno
                })

average_param_count = sum(all_param_counts) / len(all_param_counts) if all_param_counts else 0

result = {
    "violations": violations,
    "passed": len(violations) == 0,
    "averageParamCount": average_param_count,
    "allParamCounts": all_param_counts,
}

print(json.dumps(result))