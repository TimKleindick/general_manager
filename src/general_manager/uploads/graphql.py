"""Graphene contract for beginning one secure file upload."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import cast, TYPE_CHECKING

import graphene
from graphql import GraphQLError

from general_manager.api.graphql_errors import BigIntScalar
from general_manager.uploads.config import get_file_upload_settings
from general_manager.uploads.errors import UploadError, stable_upload_error
from general_manager.uploads.services import (
    BeginFileUploadRequest,
    UploadChecksum,
    begin_file_upload,
)
from general_manager.uploads.types import (
    ChecksumAlgorithm,
    UploadOperation,
    UploadTransport,
)

if TYPE_CHECKING:
    from graphene import ResolveInfo


BEGIN_FILE_UPLOAD_MUTATION_NAME = "beginFileUpload"
_FILE_UPLOAD_MUTATION_MARKER = "_general_manager_file_upload_mutation"


class FileUploadMutationRegistrationError(ValueError):
    """Raised when an application mutation occupies the reserved upload name."""

    def __init__(self) -> None:
        super().__init__(
            "The GraphQL mutation name 'beginFileUpload' is reserved for file uploads."
        )


UploadOperationEnum = graphene.Enum.from_enum(
    UploadOperation,
    name="UploadOperation",
    description={
        None: "How the file will be attached to a record.",
        UploadOperation.CREATE: "Attach the file when creating a new record.",
        UploadOperation.UPDATE: "Attach the file when updating an existing record.",
    }.get,
)
ChecksumAlgorithmEnum = graphene.Enum.from_enum(
    ChecksumAlgorithm,
    name="ChecksumAlgorithm",
    description={
        None: "Algorithm used to compute an upload checksum.",
        ChecksumAlgorithm.SHA256: "SHA-256 of the exact file bytes.",
    }.get,
)
UploadTransportEnum = graphene.Enum.from_enum(
    UploadTransport,
    name="UploadTransport",
    description={
        None: "Where to send the bytes before attaching the file.",
        UploadTransport.DIRECT: "Send the bytes directly to the returned storage URL.",
        UploadTransport.PROXY: "Send the bytes through the application's upload endpoint.",
    }.get,
)


class ChecksumInput(graphene.InputObjectType):  # type: ignore[misc]
    """Required SHA-256 declaration for the bytes to be transferred."""

    algorithm = ChecksumAlgorithmEnum(
        required=True, description="Algorithm used to compute the digest."
    )
    digest = graphene.String(
        required=True,
        description="SHA-256 digest encoded as 64 hexadecimal characters or standard Base64.",
    )


class UploadHeader(graphene.ObjectType):  # type: ignore[misc]
    """An HTTP request header for transferring the upload bytes."""

    name = graphene.String(required=True, description="HTTP request header name.")
    value = graphene.String(
        required=True, description="Value to send for this HTTP request header."
    )


class BeginFileUpload(graphene.Mutation):  # type: ignore[misc]
    """Prepare a file transfer and issue a token for the mutation that attaches it."""

    class Arguments:
        manager = graphene.String(
            required=True,
            description="Registered GeneralManager name that owns the file field.",
        )
        field = graphene.String(
            required=True,
            description="Python attribute name of the editable file or image field.",
        )
        operation = UploadOperationEnum(
            required=True,
            description="Whether a create or update will attach this file.",
        )
        object_id = graphene.ID(
            description="Existing record identifier for UPDATE. Omit for CREATE."
        )
        filename = graphene.String(
            required=True,
            description="Original file name without any directory components.",
        )
        size = BigIntScalar(
            required=True,
            description="Exact size in bytes. Use a base-10 integer string to preserve precision.",
        )
        content_type = graphene.String(
            required=True,
            description="MIME type of the bytes being sent, such as application/pdf.",
        )
        checksum = graphene.Argument(
            ChecksumInput,
            required=True,
            description="Expected SHA-256 checksum of the exact bytes being sent.",
        )

    token = graphene.String(
        required=True,
        description="Opaque, single-use token to pass to the file mutation after transfer.",
    )
    transport = graphene.Field(
        UploadTransportEnum, required=True, description="Where to send the file bytes."
    )
    upload_url = graphene.String(
        required=True, description="URL to which the file bytes must be sent."
    )
    method = graphene.String(
        required=True, description="HTTP method for sending the file bytes (PUT)."
    )
    headers = graphene.List(
        graphene.NonNull(UploadHeader),
        required=True,
        description="HTTP headers to send with the file transfer.",
    )
    expires_at = graphene.DateTime(
        required=True, description="Time when this upload intent expires."
    )
    _general_manager_file_upload_mutation = True

    @staticmethod
    def mutate(
        _root: object,
        info: ResolveInfo,
        *,
        manager: str,
        field: str,
        operation: UploadOperation | str,
        filename: str,
        size: int,
        content_type: str,
        checksum: object,
        object_id: object | None = None,
    ) -> BeginFileUpload:
        """Delegate validation/persistence and map only expected safe errors."""

        checksum_algorithm = (
            checksum.get("algorithm")
            if isinstance(checksum, Mapping)
            else getattr(checksum, "algorithm", None)
        )
        checksum_digest = (
            checksum.get("digest")
            if isinstance(checksum, Mapping)
            else getattr(checksum, "digest", None)
        )
        graphql_error: GraphQLError | None = None
        try:
            result = begin_file_upload(
                user=getattr(info.context, "user", None),
                request=BeginFileUploadRequest(
                    manager=manager,
                    field=field,
                    operation=operation,
                    object_id=object_id,
                    filename=filename,
                    size=size,
                    content_type=content_type,
                    checksum=UploadChecksum(
                        algorithm=cast(
                            ChecksumAlgorithm | str,
                            checksum_algorithm,
                        ),
                        digest=cast(str, checksum_digest),
                    ),
                ),
            )
        except UploadError as error:
            public_error = stable_upload_error(error)
            graphql_error = GraphQLError(
                public_error.default_message,
                extensions={"code": public_error.code},
            )

        if graphql_error is not None:
            # Raise outside the handler so GraphQL never retains the service
            # exception (or an unsafe chain supplied by a custom integration).
            raise graphql_error

        instructions = result.instructions
        return BeginFileUpload(
            token=result.token,
            transport=instructions.transport,
            upload_url=instructions.url,
            method=instructions.method,
            headers=[
                UploadHeader(name=name, value=value)
                for name, value in instructions.headers.items()
            ],
            expires_at=result.expires_at,
        )


def register_file_upload_mutation(
    mutations: MutableMapping[str, type[graphene.Mutation]],
) -> None:
    """Idempotently synchronize the framework-owned mutation registration."""

    existing = mutations.get(BEGIN_FILE_UPLOAD_MUTATION_NAME)
    owned = bool(
        existing is not None
        and getattr(existing, _FILE_UPLOAD_MUTATION_MARKER, False) is True
    )
    if not get_file_upload_settings().enabled:
        if owned:
            mutations.pop(BEGIN_FILE_UPLOAD_MUTATION_NAME, None)
        return
    if existing is not None and not owned:
        raise FileUploadMutationRegistrationError
    mutations[BEGIN_FILE_UPLOAD_MUTATION_NAME] = BeginFileUpload
