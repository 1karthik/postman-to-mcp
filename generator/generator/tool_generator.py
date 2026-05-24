from typing import Any

from generator.models import ApiEndpoint


def generate_tool_code(endpoint: ApiEndpoint) -> str:
    """Generate the MCP tool function code for a single endpoint."""
    func_name = endpoint.id
    params = []
    param_docs = []

    for pp in endpoint.path_params:
        params.append(f"    {pp.name}: str")
        param_docs.append(f"        {pp.name}: Path parameter")

    for qp in endpoint.query_params:
        var_name = qp.name.replace("-", "_").replace(" ", "_")
        params.append(f"    {var_name}: str = ''")
        param_docs.append(f"        {var_name}: Query parameter")

    body_type = "dict | None"
    if endpoint.request_body and endpoint.request_body.schema_:
        body_type = "dict"
    if endpoint.request_body and endpoint.request_body.example:
        if isinstance(endpoint.request_body.example, dict):
            for key in endpoint.request_body.example:
                var_name = key.replace("-", "_").replace(" ", "_")
                params.append(f"    {var_name}: Any = None")
                param_docs.append(f"        {var_name}: Body field")

    params_str = "\n".join(params)
    doc_str = f"""{endpoint.description or endpoint.name}
    
    {endpoint.method} {endpoint.path}
    
{chr(10).join(param_docs) if param_docs else "        No parameters"}"""

    path_var = endpoint.path
    for pp in endpoint.path_params:
        path_var = path_var.replace(f":{pp.name}", "{" + f"${{{pp.name}}}" + "}")

    code = f"""@mcp.tool()
def {func_name}(
{params_str}
) -> str:
    \"\"\"{doc_str}\"\"\"
    import json
    
    _path = "{endpoint.path}"
"""
    for pp in endpoint.path_params:
        code += f"""    _path = _path.replace(":{pp.name}", {pp.name})
"""

    code += f"""
    _params = {{}}
"""
    for qp in endpoint.query_params:
        var_name = qp.name.replace("-", "_").replace(" ", "_")
        code += f"""    if {var_name}:
        _params["{qp.name}"] = {var_name}
"""

    code += """
    _body = None
"""
    if endpoint.request_body and endpoint.request_body.example:
        if isinstance(endpoint.request_body.example, dict):
            code += "    _body = {\n"
            for key in endpoint.request_body.example:
                var_name = key.replace("-", "_").replace(" ", "_")
                code += f'        "{key}": {var_name},\n'
            code += "    }\n"

    code += """
    try:
        result = http_client.request(
            method=\"""" + endpoint.method + """\",
            path=_path,
            params=_params,
            json_body=_body,
        )
        return json.dumps(result, indent=2, default=str)
    except Exception as _e:
        return json.dumps({"error": str(_e)})

"""

    return code
