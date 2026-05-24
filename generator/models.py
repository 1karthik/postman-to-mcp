from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, Any


class Header(BaseModel):
    key: str
    value: str
    description: Optional[str] = None


class QueryParam(BaseModel):
    name: str
    value: Optional[str] = None
    description: Optional[str] = None
    required: bool = False


class PathParam(BaseModel):
    name: str
    value: Optional[str] = None
    required: bool = True


class RequestBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    content_type: Optional[str] = None
    schema_: Optional[dict] = Field(default=None, alias="schema")
    example: Optional[Any] = None


class AuthConfig(BaseModel):
    type: str = "noauth"
    key: Optional[str] = None
    value: Optional[str] = None
    added_to: str = "header"


class ApiEndpoint(BaseModel):
    id: str
    name: str
    method: str
    url: str
    path: str
    headers: list[Header] = []
    query_params: list[QueryParam] = []
    path_params: list[PathParam] = []
    request_body: Optional[RequestBody] = None
    auth: Optional[AuthConfig] = None
    description: Optional[str] = None


class RuntimeConfig(BaseModel):
    base_url: str = ""
    pfx_path: Optional[str] = None
    pfx_password: Optional[str] = None
    ca_bundle_path: Optional[str] = None
    ssl_verify: bool = True
    api_key: Optional[str] = None
    bearer_token: Optional[str] = None
    cert_path: Optional[str] = None
    key_path: Optional[str] = None
    timeout: int = 30
    retry_count: int = 3


class PostmanCollectionData(BaseModel):
    name: str
    description: Optional[str] = None
    base_url: Optional[str] = None
    endpoints: list[ApiEndpoint] = []
    variables: dict[str, str] = {}
    auth: Optional[AuthConfig] = None
