from typing import Any

import graphene
import pytest

from general_manager.api.graphql_errors import (
    MeasurementScalar,
    MeasurementType,
    PageInfo,
)
from general_manager.uploads.graphql import BeginFileUpload
from general_manager.uploads.graphql_types import StoredFile, StoredImage, UploadToken


class Query(graphene.ObjectType):
    page = graphene.Field(PageInfo)
    measurement = graphene.Field(MeasurementType, amount=MeasurementScalar())
    stored_file = graphene.Field(StoredFile)
    stored_image = graphene.Field(StoredImage)
    upload_token = graphene.Field(UploadToken)


class Mutation(graphene.ObjectType):
    begin_file_upload = BeginFileUpload.Field()


SCHEMA = graphene.Schema(query=Query, mutation=Mutation)


def _type(name: str) -> dict[str, Any]:
    result = SCHEMA.execute(
        """
        query Descriptions($name: String!) {
          __type(name: $name) {
            description
            fields { name description args { name description } }
            inputFields { name description }
            enumValues { name description }
          }
        }
        """,
        variable_values={"name": name},
    )
    assert result.errors is None
    assert result.data is not None
    assert result.data["__type"] is not None
    return result.data["__type"]


def _descriptions(entries: list[dict[str, Any]]) -> dict[str, str]:
    assert all(
        entry["description"] and entry["description"].strip() for entry in entries
    )
    return {entry["name"]: entry["description"] for entry in entries}


def test_page_metadata_explains_pagination_and_unknown_totals() -> None:
    page = _type("PageInfo")
    assert page["description"]
    fields = _descriptions(page["fields"])
    assert (
        "groups" in fields["totalCount"] and "before pagination" in fields["totalCount"]
    )
    assert "null" in fields["totalCount"].lower() and "null" in fields["pageSize"]
    assert "1" in fields["currentPage"]
    assert "zero" in fields["totalPages"] and "null" in fields["totalPages"]


def test_measurements_explain_magnitudes_units_and_dimensionless_input() -> None:
    measurement = _type("MeasurementType")
    assert measurement["description"]
    fields = _descriptions(measurement["fields"])
    assert "target" in fields["value"] and "precision" in fields["value"]
    assert "magnitude" in fields["unit"] and "dimensionless" in fields["unit"]
    assert "dimensionless" in _type("MeasurementScalar")["description"]


def test_file_metadata_explains_size_units_nullable_download_and_status() -> None:
    stored_file = _type("StoredFile")
    assert stored_file["description"]
    fields = _descriptions(stored_file["fields"])
    assert "bytes" in fields["size"] and "string" in fields["size"]
    assert "SHA-256" in fields["checksum"]
    assert "null" in fields["downloadUrl"] and "public" in fields["expiresAt"]
    stored_image = _type("StoredImage")
    assert stored_image["description"]
    image_fields = _descriptions(stored_image["fields"])
    assert all(
        image_fields[name] == description for name, description in fields.items()
    )
    assert all("pixels" in image_fields[axis] for axis in ("width", "height"))
    assert set(_descriptions(_type("StoredFileStatus")["enumValues"])) == {
        "AVAILABLE",
        "PROCESSING",
        "FAILED",
    }


def test_begin_upload_explains_inputs_and_transfer_instructions() -> None:
    (begin_upload,) = _type("Mutation")["fields"]
    assert begin_upload["name"] == "beginFileUpload"
    assert begin_upload["description"]
    inputs = _descriptions(begin_upload["args"])
    assert "Python" in inputs["field"]
    assert "UPDATE" in inputs["objectId"] and "CREATE" in inputs["objectId"]
    assert "bytes" in inputs["size"]
    assert "SHA-256" in inputs["checksum"]
    outputs = _descriptions(_type("BeginFileUpload")["fields"])
    assert "single-use" in outputs["token"] and "PUT" in outputs["method"]
    assert "beginFileUpload" in _type("UploadToken")["description"]
    assert set(_descriptions(_type("UploadHeader")["fields"])) == {"name", "value"}
    checksum = _descriptions(_type("ChecksumInput")["inputFields"])
    assert "hexadecimal" in checksum["digest"] and "Base64" in checksum["digest"]


@pytest.mark.parametrize(
    ("name", "members"),
    [
        ("UploadOperation", {"CREATE", "UPDATE"}),
        ("UploadTransport", {"DIRECT", "PROXY"}),
        ("ChecksumAlgorithm", {"SHA256"}),
    ],
)
def test_upload_enums_describe_each_alternative(name: str, members: set[str]) -> None:
    enum = _type(name)
    assert enum["description"]
    assert set(_descriptions(enum["enumValues"])) == members
