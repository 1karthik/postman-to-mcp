"""Tests for the Postman Collection Parser."""

import json
from pathlib import Path

from generator.parser.postman_parser import parse_postman_collection


SAMPLE_COLLECTION = {
    "info": {
        "name": "Pet Store API",
        "description": "A sample pet store API",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/",
    },
    "item": [
        {
            "name": "Pets",
            "item": [
                {
                    "name": "Get Pets",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "https://api.petstore.com/v1/pets?limit=10",
                            "protocol": "https",
                            "host": ["api", "petstore", "com"],
                            "path": ["v1", "pets"],
                            "query": [
                                {
                                    "key": "limit",
                                    "value": "10",
                                    "description": "Max results",
                                }
                            ],
                        },
                        "description": "Get a list of pets",
                    },
                },
                {
                    "name": "Create Pet",
                    "request": {
                        "method": "POST",
                        "url": {
                            "raw": "https://api.petstore.com/v1/pets",
                            "protocol": "https",
                            "host": ["api", "petstore", "com"],
                            "path": ["v1", "pets"],
                        },
                        "header": [
                            {
                                "key": "Content-Type",
                                "value": "application/json",
                            }
                        ],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "name": "Buddy",
                                "species": "dog",
                                "age": 3,
                            }),
                        },
                        "auth": {
                            "type": "bearer",
                            "bearer": [{"key": "token", "value": "test-token"}],
                        },
                    },
                },
            ],
        },
        {
            "name": "Get Pet By ID",
            "request": {
                "method": "GET",
                "url": {
                    "raw": "https://api.petstore.com/v1/pets/:petId",
                    "protocol": "https",
                    "host": ["api", "petstore", "com"],
                    "path": ["v1", "pets", ":petId"],
                },
            },
        },
    ],
}


def test_parse_basic_collection(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)

    assert result.name == "Pet Store API"
    assert result.description == "A sample pet store API"
    assert len(result.endpoints) == 3


def test_parse_endpoint_methods(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    methods = [ep.method for ep in result.endpoints]

    assert "GET" in methods
    assert "POST" in methods


def _find_ep(endpoints, method, path):
    """Helper to find an endpoint by method and path suffix."""
    matches = [ep for ep in endpoints if ep.method == method and ep.path == path]
    if not matches:
        matches = [ep for ep in endpoints if ep.method == method and path in ep.path]
    return matches[0] if matches else None


def test_parse_query_params(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    get_pets = _find_ep(result.endpoints, "GET", "/v1/pets")

    assert get_pets is not None
    assert len(get_pets.query_params) == 1
    assert get_pets.query_params[0].name == "limit"
    assert get_pets.query_params[0].value == "10"


def test_parse_path_params(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    get_by_id = _find_ep(result.endpoints, "GET", "/v1/pets/:petId")

    assert get_by_id is not None
    assert len(get_by_id.path_params) == 1
    assert get_by_id.path_params[0].name == "petId"


def test_parse_request_body(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    create_pet = _find_ep(result.endpoints, "POST", "/v1/pets")

    assert create_pet is not None
    assert create_pet.request_body is not None
    assert create_pet.request_body.content_type == "application/json"
    assert create_pet.request_body.example is not None
    assert create_pet.request_body.example["name"] == "Buddy"


def test_parse_auth(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    create_pet = _find_ep(result.endpoints, "POST", "/v1/pets")

    assert create_pet is not None
    assert create_pet.auth is not None
    assert create_pet.auth.type == "bearer"


def test_parse_base_url(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    assert result.base_url == "https://api.petstore.com"


def test_endpoint_id_generation(tmp_path: Path):
    file_path = tmp_path / "collection.json"
    file_path.write_text(json.dumps(SAMPLE_COLLECTION))

    result = parse_postman_collection(file_path)
    ids = {ep.id for ep in result.endpoints}

    assert "get_v1_pets" in ids
    assert "post_v1_pets" in ids
