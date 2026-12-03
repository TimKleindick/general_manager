"""Central registry for lazy public API exports.

Each entry maps a public name to either the module path string or a
``(module_path, attribute_name)`` tuple. A plain string means that the public
name and the attribute name are identical.
"""

from __future__ import annotations

from typing import Mapping

LazyExportMap = Mapping[str, str | tuple[str, str]]


GENERAL_MANAGER_EXPORTS: LazyExportMap = {
    "BulkCreateEligibility": (
        "general_manager.interface.capabilities.orm.bulk",
        "BulkCreateEligibility",
    ),
    "bulk_create_eligibility": (
        "general_manager.interface.capabilities.orm.bulk",
        "bulk_create_eligibility",
    ),
    "BatchRefreshDisconnect": (
        "general_manager.cache.batch_refresh",
        "BatchRefreshDisconnect",
    ),
    "connect_batch_refresh_receiver": (
        "general_manager.cache.batch_refresh",
        "connect_batch_refresh_receiver",
    ),
    "GraphQL": ("general_manager.api.graphql", "GraphQL"),
    "GraphQLType": ("general_manager.api.graphql_type", "GraphQLType"),
    "graph_ql_property": ("general_manager.api.property", "graph_ql_property"),
    "graph_ql_mutation": ("general_manager.api.mutation", "graph_ql_mutation"),
    "GeneralManager": ("general_manager.manager.general_manager", "GeneralManager"),
    "CreateManyBatchResult": (
        "general_manager.manager.bulk_create",
        "CreateManyBatchResult",
    ),
    "CreateManyError": ("general_manager.manager.bulk_create", "CreateManyError"),
    "CreateManyInvalidBatchSizeError": (
        "general_manager.manager.bulk_create",
        "CreateManyInvalidBatchSizeError",
    ),
    "CreateManyPostCommitError": (
        "general_manager.manager.bulk_create",
        "CreateManyPostCommitError",
    ),
    "CreateManyUnsupportedError": (
        "general_manager.manager.bulk_create",
        "CreateManyUnsupportedError",
    ),
    "Input": ("general_manager.manager.input", "Input"),
    "CalculationParameter": ("general_manager.manager.input", "CalculationParameter"),
    "FieldConfig": ("general_manager.search.config", "FieldConfig"),
    "IndexConfig": ("general_manager.search.config", "IndexConfig"),
    "SearchConfigProtocol": ("general_manager.search.config", "SearchConfigProtocol"),
    "SearchConfigSpec": ("general_manager.search.config", "SearchConfigSpec"),
    "SearchChange": ("general_manager.search.config", "SearchChange"),
    "SearchInvalidationRule": (
        "general_manager.search.config",
        "SearchInvalidationRule",
    ),
    "resolve_search_config": (
        "general_manager.search.config",
        "resolve_search_config",
    ),
    "iter_index_names": ("general_manager.search.config", "iter_index_names"),
    "SearchBackend": ("general_manager.search.backend", "SearchBackend"),
    "SearchIndexer": ("general_manager.search.indexer", "SearchIndexer"),
    "configure_search_backend": (
        "general_manager.search.backend_registry",
        "configure_search_backend",
    ),
    "configure_search_backend_from_settings": (
        "general_manager.search.backend_registry",
        "configure_search_backend_from_settings",
    ),
    "get_search_backend": (
        "general_manager.search.backend_registry",
        "get_search_backend",
    ),
    "get_logger": ("general_manager.logging", "get_logger"),
    "CalculationInterface": (
        "general_manager.interface.interfaces.calculation",
        "CalculationInterface",
    ),
    "DatabaseInterface": (
        "general_manager.interface.interfaces.database",
        "DatabaseInterface",
    ),
    "ExcelInterface": (
        "general_manager.interface.interfaces.excel",
        "ExcelInterface",
    ),
    "ExcelField": ("general_manager.interface.excel", "ExcelField"),
    "ExcelCharField": ("general_manager.interface.excel", "ExcelCharField"),
    "ExcelIntegerField": ("general_manager.interface.excel", "ExcelIntegerField"),
    "ExcelDecimalField": ("general_manager.interface.excel", "ExcelDecimalField"),
    "ExistingModelInterface": (
        "general_manager.interface.interfaces.existing_model",
        "ExistingModelInterface",
    ),
    "ReadOnlyInterface": (
        "general_manager.interface.interfaces.read_only",
        "ReadOnlyInterface",
    ),
    "RequestInterface": (
        "general_manager.interface.interfaces.request",
        "RequestInterface",
    ),
    "RemoteManagerInterface": (
        "general_manager.interface.interfaces.remote_manager",
        "RemoteManagerInterface",
    ),
    "ManagerBasedPermission": (
        "general_manager.permission.manager_based_permission",
        "ManagerBasedPermission",
    ),
    "AdditiveManagerPermission": (
        "general_manager.permission.manager_based_permission",
        "AdditiveManagerPermission",
    ),
    "OverrideManagerPermission": (
        "general_manager.permission.manager_based_permission",
        "OverrideManagerPermission",
    ),
    "register_permission": (
        "general_manager.permission.permission_checks",
        "register_permission",
    ),
    "permission_functions": (
        "general_manager.permission.permission_checks",
        "permission_functions",
    ),
    "Rule": ("general_manager.rule.rule", "Rule"),
}


API_EXPORTS: LazyExportMap = {
    "as_of": ("general_manager.as_of", "as_of"),
    "current_as_of_date": ("general_manager.as_of", "current_as_of_date"),
    "InvalidSearchDateError": (
        "general_manager.as_of",
        "InvalidSearchDateError",
    ),
    "HistoricalContextConflictError": (
        "general_manager.as_of",
        "HistoricalContextConflictError",
    ),
    "HistoricalMutationError": (
        "general_manager.as_of",
        "HistoricalMutationError",
    ),
    "HistoricalReadNotSupportedError": (
        "general_manager.as_of",
        "HistoricalReadNotSupportedError",
    ),
    "GraphQL": ("general_manager.api.graphql", "GraphQL"),
    "bulk_data_change_notifications": (
        "general_manager.api.notification_batching",
        "bulk_data_change_notifications",
    ),
    "PublicGraphQLError": (
        "general_manager.api.graphql_errors",
        "PublicGraphQLError",
    ),
    "GraphQLPropertyReturnAnnotationError": (
        "general_manager.api.property",
        "GraphQLPropertyReturnAnnotationError",
    ),
    "GraphQLPropertyTimeoutConfigurationError": (
        "general_manager.api.property",
        "GraphQLPropertyTimeoutConfigurationError",
    ),
    "GraphQLPropertyWarmUpConfigurationError": (
        "general_manager.api.property",
        "GraphQLPropertyWarmUpConfigurationError",
    ),
    "MeasurementType": ("general_manager.api.graphql", "MeasurementType"),
    "MeasurementScalar": ("general_manager.api.graphql", "MeasurementScalar"),
    "RemoteInvalidationClient": (
        "general_manager.api.remote_invalidation_client",
        "RemoteInvalidationClient",
    ),
    "graph_ql_property": ("general_manager.api.property", "graph_ql_property"),
    "graph_ql_mutation": ("general_manager.api.mutation", "graph_ql_mutation"),
    "FileUploadPolicy": (
        "general_manager.uploads.config",
        "FileUploadPolicy",
    ),
    "FileInspection": ("general_manager.uploads.config", "FileInspection"),
    "FileContentInspector": (
        "general_manager.uploads.config",
        "FileContentInspector",
    ),
    "FileUploadConfigurationError": (
        "general_manager.uploads.config",
        "FileUploadConfigurationError",
    ),
    "register_upload_adapter": (
        "general_manager.uploads.public",
        "register_upload_adapter",
    ),
    "UploadAdapter": ("general_manager.uploads.adapters", "UploadAdapter"),
    "UploadFinalizationAdapter": (
        "general_manager.uploads.adapters",
        "UploadFinalizationAdapter",
    ),
    "ExactPublicDownloadAdapter": (
        "general_manager.uploads.adapters",
        "ExactPublicDownloadAdapter",
    ),
    "ProxyUploadSink": (
        "general_manager.uploads.adapters",
        "ProxyUploadSink",
    ),
    "UploadAdapterFactory": (
        "general_manager.uploads.adapters",
        "UploadAdapterFactory",
    ),
    "UploadInstructions": (
        "general_manager.uploads.adapters",
        "UploadInstructions",
    ),
    "ClaimedObject": ("general_manager.uploads.adapters", "ClaimedObject"),
    "ObjectVersion": ("general_manager.uploads.types", "ObjectVersion"),
    "UploadTransport": ("general_manager.uploads.types", "UploadTransport"),
    "UploadOperation": ("general_manager.uploads.types", "UploadOperation"),
    "preflight_upload_tokens": (
        "general_manager.uploads.services",
        "preflight_upload_tokens",
    ),
    "StoredFileStatus": ("general_manager.uploads.types", "StoredFileStatus"),
    "UploadToken": ("general_manager.uploads.graphql_types", "UploadToken"),
    "StoredFile": ("general_manager.uploads.graphql_types", "StoredFile"),
    "StoredImage": ("general_manager.uploads.graphql_types", "StoredImage"),
    "UploadError": ("general_manager.uploads.errors", "UploadError"),
    "UploadExpiredError": (
        "general_manager.uploads.errors",
        "UploadExpiredError",
    ),
    "UploadTokenInvalidError": (
        "general_manager.uploads.errors",
        "UploadTokenInvalidError",
    ),
    "UploadIncompleteError": (
        "general_manager.uploads.errors",
        "UploadIncompleteError",
    ),
    "UploadAlreadyConsumedError": (
        "general_manager.uploads.errors",
        "UploadAlreadyConsumedError",
    ),
    "UploadTransferConflictError": (
        "general_manager.uploads.errors",
        "UploadTransferConflictError",
    ),
    "UploadSupersededError": (
        "general_manager.uploads.errors",
        "UploadSupersededError",
    ),
    "UploadBindingMismatchError": (
        "general_manager.uploads.errors",
        "UploadBindingMismatchError",
    ),
    "UploadSizeMismatchError": (
        "general_manager.uploads.errors",
        "UploadSizeMismatchError",
    ),
    "UploadChecksumMismatchError": (
        "general_manager.uploads.errors",
        "UploadChecksumMismatchError",
    ),
    "InvalidFileTypeError": (
        "general_manager.uploads.errors",
        "InvalidFileTypeError",
    ),
    "InvalidImageError": ("general_manager.uploads.errors", "InvalidImageError"),
    "UploadBackendUnsupportedError": (
        "general_manager.uploads.errors",
        "UploadBackendUnsupportedError",
    ),
    "UploadStorageChangedError": (
        "general_manager.uploads.errors",
        "UploadStorageChangedError",
    ),
    "UploadObjectMissingError": (
        "general_manager.uploads.errors",
        "UploadObjectMissingError",
    ),
    "UploadFinalizationFailedError": (
        "general_manager.uploads.errors",
        "UploadFinalizationFailedError",
    ),
    "UploadStorageError": (
        "general_manager.uploads.errors",
        "UploadStorageError",
    ),
    "UploadAuthenticationError": (
        "general_manager.uploads.errors",
        "UploadAuthenticationError",
    ),
    "UploadManagerInvalidError": (
        "general_manager.uploads.errors",
        "UploadManagerInvalidError",
    ),
    "UploadFieldInvalidError": (
        "general_manager.uploads.errors",
        "UploadFieldInvalidError",
    ),
    "UploadOperationInvalidError": (
        "general_manager.uploads.errors",
        "UploadOperationInvalidError",
    ),
    "UploadTargetUnavailableError": (
        "general_manager.uploads.errors",
        "UploadTargetUnavailableError",
    ),
    "InvalidUploadFilenameError": (
        "general_manager.uploads.errors",
        "InvalidUploadFilenameError",
    ),
    "InvalidUploadSizeError": (
        "general_manager.uploads.errors",
        "InvalidUploadSizeError",
    ),
    "InvalidUploadChecksumError": (
        "general_manager.uploads.errors",
        "InvalidUploadChecksumError",
    ),
    "UploadQuotaExceededError": (
        "general_manager.uploads.errors",
        "UploadQuotaExceededError",
    ),
    "UploadRateLimitExceededError": (
        "general_manager.uploads.errors",
        "UploadRateLimitExceededError",
    ),
    "UploadDatabaseMismatchError": (
        "general_manager.uploads.errors",
        "UploadDatabaseMismatchError",
    ),
}


FACTORY_EXPORTS: LazyExportMap = {
    "AutoFactory": ("general_manager.factory.auto_factory", "AutoFactory"),
    "lazy_measurement": ("general_manager.factory.factory_methods", "lazy_measurement"),
    "lazy_delta_date": ("general_manager.factory.factory_methods", "lazy_delta_date"),
    "lazy_project_name": (
        "general_manager.factory.factory_methods",
        "lazy_project_name",
    ),
    "lazy_date_today": ("general_manager.factory.factory_methods", "lazy_date_today"),
    "lazy_date_between": (
        "general_manager.factory.factory_methods",
        "lazy_date_between",
    ),
    "lazy_date_time_between": (
        "general_manager.factory.factory_methods",
        "lazy_date_time_between",
    ),
    "lazy_integer": ("general_manager.factory.factory_methods", "lazy_integer"),
    "lazy_decimal": ("general_manager.factory.factory_methods", "lazy_decimal"),
    "lazy_choice": ("general_manager.factory.factory_methods", "lazy_choice"),
    "lazy_sequence": ("general_manager.factory.factory_methods", "lazy_sequence"),
    "lazy_boolean": ("general_manager.factory.factory_methods", "lazy_boolean"),
    "lazy_uuid": ("general_manager.factory.factory_methods", "lazy_uuid"),
    "lazy_faker_name": ("general_manager.factory.factory_methods", "lazy_faker_name"),
    "lazy_faker_email": ("general_manager.factory.factory_methods", "lazy_faker_email"),
    "lazy_faker_sentence": (
        "general_manager.factory.factory_methods",
        "lazy_faker_sentence",
    ),
    "lazy_faker_address": (
        "general_manager.factory.factory_methods",
        "lazy_faker_address",
    ),
    "lazy_faker_url": ("general_manager.factory.factory_methods", "lazy_faker_url"),
}


MEASUREMENT_EXPORTS: LazyExportMap = {
    "Measurement": ("general_manager.measurement.measurement", "Measurement"),
    "ureg": ("general_manager.measurement.measurement", "ureg"),
    "currency_units": ("general_manager.measurement.measurement", "currency_units"),
    "MeasurementField": (
        "general_manager.measurement.measurement_field",
        "MeasurementField",
    ),
}


DATAFRAME_EXPORTS: LazyExportMap = {
    "DataFrameMeasurementError": (
        "general_manager.dataframes.measurements",
        "DataFrameMeasurementError",
    ),
    "InvalidDataFrameMeasurementValueError": (
        "general_manager.dataframes.measurements",
        "InvalidDataFrameMeasurementValueError",
    ),
    "MeasurementDataFrameColumnCollisionError": (
        "general_manager.dataframes.measurements",
        "MeasurementDataFrameColumnCollisionError",
    ),
    "MissingMeasurementDataFrameColumnError": (
        "general_manager.dataframes.measurements",
        "MissingMeasurementDataFrameColumnError",
    ),
    "PandasNotInstalledError": (
        "general_manager.dataframes.measurements",
        "PandasNotInstalledError",
    ),
    "collapse_measurements": (
        "general_manager.dataframes.measurements",
        "collapse_measurements",
    ),
    "expand_measurements": (
        "general_manager.dataframes.measurements",
        "expand_measurements",
    ),
    "from_dataframe": ("general_manager.dataframes.measurements", "from_dataframe"),
    "to_dataframe": ("general_manager.dataframes.measurements", "to_dataframe"),
}


UTILS_EXPORTS: LazyExportMap = {
    "none_to_zero": ("general_manager.utils._none_to_zero", "none_to_zero"),
    "args_to_kwargs": ("general_manager.utils._args_to_kwargs", "args_to_kwargs"),
    "make_cache_key": ("general_manager.utils._make_cache_key", "make_cache_key"),
    "UnknownInputFieldError": (
        "general_manager.utils.filter_parser",
        "UnknownInputFieldError",
    ),
    "parse_filters": ("general_manager.utils.filter_parser", "parse_filters"),
    "create_filter_function": (
        "general_manager.utils.filter_parser",
        "create_filter_function",
    ),
    "snake_to_pascal": ("general_manager.utils.format_string", "snake_to_pascal"),
    "snake_to_camel": ("general_manager.utils.format_string", "snake_to_camel"),
    "pascal_to_snake": ("general_manager.utils.format_string", "pascal_to_snake"),
    "camel_to_snake": ("general_manager.utils.format_string", "camel_to_snake"),
    "CustomJSONEncoder": ("general_manager.utils.json_encoder", "CustomJSONEncoder"),
    "PathMap": ("general_manager.utils.path_mapping", "PathMap"),
}


PERMISSION_EXPORTS: LazyExportMap = {
    "AdditiveManagerPermission": (
        "general_manager.permission.manager_based_permission",
        "AdditiveManagerPermission",
    ),
    "BasePermission": ("general_manager.permission.base_permission", "BasePermission"),
    "ManagerBasedPermission": (
        "general_manager.permission.manager_based_permission",
        "ManagerBasedPermission",
    ),
    "MutationPermission": (
        "general_manager.permission.mutation_permission",
        "MutationPermission",
    ),
    "PermissionDataManager": (
        "general_manager.permission.permission_data_manager",
        "PermissionDataManager",
    ),
    "InvalidPermissionDataError": (
        "general_manager.permission.permission_data_manager",
        "InvalidPermissionDataError",
    ),
    "PermissionFilterDecision": (
        "general_manager.permission.permission_checks",
        "PermissionFilterDecision",
    ),
    "register_permission": (
        "general_manager.permission.permission_checks",
        "register_permission",
    ),
    "permission_functions": (
        "general_manager.permission.permission_checks",
        "permission_functions",
    ),
    "OverrideManagerPermission": (
        "general_manager.permission.manager_based_permission",
        "OverrideManagerPermission",
    ),
    "configure_audit_logger": (
        "general_manager.permission.audit",
        "configure_audit_logger",
    ),
    "configure_audit_logger_from_settings": (
        "general_manager.permission.audit",
        "configure_audit_logger_from_settings",
    ),
    "FileAuditLogger": (
        "general_manager.permission.audit",
        "FileAuditLogger",
    ),
    "DatabaseAuditLogger": (
        "general_manager.permission.audit",
        "DatabaseAuditLogger",
    ),
    "PermissionAuditEvent": (
        "general_manager.permission.audit",
        "PermissionAuditEvent",
    ),
    "AuditLogger": ("general_manager.permission.audit", "AuditLogger"),
    "CapabilityEvaluationContext": (
        "general_manager.permission.graphql_capabilities",
        "CapabilityEvaluationContext",
    ),
    "GraphQLPermissionCapability": (
        "general_manager.permission.graphql_capabilities",
        "GraphQLPermissionCapability",
    ),
    "mutation_capability": (
        "general_manager.permission.graphql_capabilities",
        "mutation_capability",
    ),
    "object_capability": (
        "general_manager.permission.graphql_capabilities",
        "object_capability",
    ),
    "permission_capability": (
        "general_manager.permission.graphql_capabilities",
        "permission_capability",
    ),
}


INTERFACE_EXPORTS: LazyExportMap = {
    "InterfaceBase": "general_manager.interface.base_interface",
    "OrmInterfaceBase": "general_manager.interface.orm_interface",
    "DatabaseInterface": "general_manager.interface.interfaces.database",
    "ExcelInterface": "general_manager.interface.interfaces.excel",
    "ExcelField": ("general_manager.interface.excel", "ExcelField"),
    "ExcelCharField": ("general_manager.interface.excel", "ExcelCharField"),
    "ExcelIntegerField": ("general_manager.interface.excel", "ExcelIntegerField"),
    "ExcelDecimalField": ("general_manager.interface.excel", "ExcelDecimalField"),
    "ExistingModelInterface": "general_manager.interface.interfaces.existing_model",
    "ReadOnlyInterface": "general_manager.interface.interfaces.read_only",
    "CalculationInterface": "general_manager.interface.interfaces.calculation",
    "RequestInterface": "general_manager.interface.interfaces.request",
    "RemoteManagerInterface": "general_manager.interface.interfaces.remote_manager",
    "RequestAuthProvider": (
        "general_manager.interface.requests",
        "RequestAuthProvider",
    ),
    "BasicAuthProvider": (
        "general_manager.interface.requests",
        "BasicAuthProvider",
    ),
    "BearerTokenAuthProvider": (
        "general_manager.interface.requests",
        "BearerTokenAuthProvider",
    ),
    "FieldMappingSerializer": (
        "general_manager.interface.requests",
        "FieldMappingSerializer",
    ),
    "HeaderApiKeyAuthProvider": (
        "general_manager.interface.requests",
        "HeaderApiKeyAuthProvider",
    ),
    "NoopRequestMetricsBackend": (
        "general_manager.interface.requests",
        "NoopRequestMetricsBackend",
    ),
    "NoopRequestTraceBackend": (
        "general_manager.interface.requests",
        "NoopRequestTraceBackend",
    ),
    "QueryApiKeyAuthProvider": (
        "general_manager.interface.requests",
        "QueryApiKeyAuthProvider",
    ),
    "RequestAuthenticationError": (
        "general_manager.interface.requests",
        "RequestAuthenticationError",
    ),
    "RequestAuthorizationError": (
        "general_manager.interface.requests",
        "RequestAuthorizationError",
    ),
    "RequestConflictError": (
        "general_manager.interface.requests",
        "RequestConflictError",
    ),
    "RequestField": ("general_manager.interface.requests", "RequestField"),
    "RequestFilter": ("general_manager.interface.requests", "RequestFilter"),
    "RequestNotFoundError": (
        "general_manager.interface.requests",
        "RequestNotFoundError",
    ),
    "RequestMutationOperation": (
        "general_manager.interface.requests",
        "RequestMutationOperation",
    ),
    "RequestQueryOperation": (
        "general_manager.interface.requests",
        "RequestQueryOperation",
    ),
    "RequestQueryPlan": ("general_manager.interface.requests", "RequestQueryPlan"),
    "RequestQueryResult": ("general_manager.interface.requests", "RequestQueryResult"),
    "RequestRetryPolicy": ("general_manager.interface.requests", "RequestRetryPolicy"),
    "RequestSchemaError": ("general_manager.interface.requests", "RequestSchemaError"),
    "RequestMetricsBackend": (
        "general_manager.interface.requests",
        "RequestMetricsBackend",
    ),
    "RequestRateLimitedError": (
        "general_manager.interface.requests",
        "RequestRateLimitedError",
    ),
    "RequestRemoteError": ("general_manager.interface.requests", "RequestRemoteError"),
    "RequestServerError": ("general_manager.interface.requests", "RequestServerError"),
    "RequestTransportConfig": (
        "general_manager.interface.requests",
        "RequestTransportConfig",
    ),
    "RequestTransportError": (
        "general_manager.interface.requests",
        "RequestTransportError",
    ),
    "RequestTransportRequest": (
        "general_manager.interface.requests",
        "RequestTransportRequest",
    ),
    "RequestTransportResponse": (
        "general_manager.interface.requests",
        "RequestTransportResponse",
    ),
    "RequestTransportStatusError": (
        "general_manager.interface.requests",
        "RequestTransportStatusError",
    ),
    "RequestTraceBackend": (
        "general_manager.interface.requests",
        "RequestTraceBackend",
    ),
    "SharedRequestTransport": (
        "general_manager.interface.requests",
        "SharedRequestTransport",
    ),
    "UrllibRequestTransport": (
        "general_manager.interface.requests",
        "UrllibRequestTransport",
    ),
}


CACHE_EXPORTS: LazyExportMap = {
    "BatchRefreshDisconnect": (
        "general_manager.cache.batch_refresh",
        "BatchRefreshDisconnect",
    ),
    "connect_batch_refresh_receiver": (
        "general_manager.cache.batch_refresh",
        "connect_batch_refresh_receiver",
    ),
    "cached": ("general_manager.cache.cache_decorator", "cached"),
    "CacheBackend": ("general_manager.cache.cache_decorator", "CacheBackend"),
    "Dependency": ("general_manager.cache.dependency_index", "Dependency"),
    "DependencyTracker": ("general_manager.cache.cache_tracker", "DependencyTracker"),
    "CalculationRunContext": (
        "general_manager.cache.run_context",
        "CalculationRunContext",
    ),
    "current_calculation_run_context": (
        "general_manager.cache.run_context",
        "current_calculation_run_context",
    ),
    "ensure_calculation_run_context": (
        "general_manager.cache.run_context",
        "ensure_calculation_run_context",
    ),
    "record_dependencies": (
        "general_manager.cache.dependency_index",
        "record_dependencies",
    ),
    "parse_dependency_identifier": (
        "general_manager.cache.dependency_index",
        "parse_dependency_identifier",
    ),
    "serialize_dependency_identifier": (
        "general_manager.cache.dependency_index",
        "serialize_dependency_identifier",
    ),
    "remove_cache_key_from_index": (
        "general_manager.cache.dependency_index",
        "remove_cache_key_from_index",
    ),
    "invalidate_cache_key": (
        "general_manager.cache.dependency_index",
        "invalidate_cache_key",
    ),
}


BUCKET_EXPORTS: LazyExportMap = {
    "Bucket": ("general_manager.bucket.base_bucket", "Bucket"),
    "BucketIndexTooLargeError": (
        "general_manager.bucket.indexing",
        "BucketIndexTooLargeError",
    ),
    "CalculationBucket": (
        "general_manager.bucket.calculation_bucket",
        "CalculationBucket",
    ),
    "DatabaseBucket": ("general_manager.bucket.database_bucket", "DatabaseBucket"),
    "DuplicateBucketIndexKeyError": (
        "general_manager.bucket.indexing",
        "DuplicateBucketIndexKeyError",
    ),
    "DuplicateProjectionFieldError": (
        "general_manager.bucket.projection",
        "DuplicateProjectionFieldError",
    ),
    "EmptyProjectionFieldsError": (
        "general_manager.bucket.projection",
        "EmptyProjectionFieldsError",
    ),
    "FlatProjectionFieldCountError": (
        "general_manager.bucket.projection",
        "FlatProjectionFieldCountError",
    ),
    "GroupBucket": ("general_manager.bucket.group_bucket", "GroupBucket"),
    "MissingBucketIndexKeyError": (
        "general_manager.bucket.indexing",
        "MissingBucketIndexKeyError",
    ),
    "RequestBucket": ("general_manager.bucket.request_bucket", "RequestBucket"),
    "UnknownProjectionFieldError": (
        "general_manager.bucket.projection",
        "UnknownProjectionFieldError",
    ),
    "UnhashableBucketIndexKeyError": (
        "general_manager.bucket.indexing",
        "UnhashableBucketIndexKeyError",
    ),
    "UnsupportedBucketIndexKeySpecError": (
        "general_manager.bucket.indexing",
        "UnsupportedBucketIndexKeySpecError",
    ),
}


MANAGER_EXPORTS: LazyExportMap = {
    "GeneralManager": ("general_manager.manager.general_manager", "GeneralManager"),
    "CreateManyBatchResult": (
        "general_manager.manager.bulk_create",
        "CreateManyBatchResult",
    ),
    "CreateManyError": ("general_manager.manager.bulk_create", "CreateManyError"),
    "CreateManyInvalidBatchSizeError": (
        "general_manager.manager.bulk_create",
        "CreateManyInvalidBatchSizeError",
    ),
    "CreateManyPostCommitError": (
        "general_manager.manager.bulk_create",
        "CreateManyPostCommitError",
    ),
    "CreateManyUnsupportedError": (
        "general_manager.manager.bulk_create",
        "CreateManyUnsupportedError",
    ),
    "TrustedOrmHydrationNotSupportedError": (
        "general_manager.manager.general_manager",
        "TrustedOrmHydrationNotSupportedError",
    ),
    "UnsupportedUnionOperandError": (
        "general_manager.manager.general_manager",
        "UnsupportedUnionOperandError",
    ),
    "GeneralManagerMeta": ("general_manager.manager.meta", "GeneralManagerMeta"),
    "Input": ("general_manager.manager.input", "Input"),
    "CalculationParameter": ("general_manager.manager.input", "CalculationParameter"),
    "InputDomain": ("general_manager.manager.input", "InputDomain"),
    "DateRangeDomain": ("general_manager.manager.input", "DateRangeDomain"),
    "NumericRangeDomain": ("general_manager.manager.input", "NumericRangeDomain"),
    "GroupManager": ("general_manager.manager.group_manager", "GroupManager"),
    "graph_ql_property": ("general_manager.api.property", "graph_ql_property"),
}


RULE_EXPORTS: LazyExportMap = {
    "Rule": ("general_manager.rule.rule", "Rule"),
    "InvalidErrorTemplateError": (
        "general_manager.rule.rule",
        "InvalidErrorTemplateError",
    ),
    "InvalidRuleHandlerConfigurationError": (
        "general_manager.rule.rule",
        "InvalidRuleHandlerConfigurationError",
    ),
    "BaseRuleHandler": ("general_manager.rule.handler", "BaseRuleHandler"),
}

SEARCH_EXPORTS: LazyExportMap = {
    "SearchIdentityFilterGroup": (
        "general_manager.search.identity",
        "SearchIdentityFilterGroup",
    ),
    "build_search_filters": ("general_manager.search.identity", "build_search_filters"),
    "FieldConfig": ("general_manager.search.config", "FieldConfig"),
    "IndexConfig": ("general_manager.search.config", "IndexConfig"),
    "SearchConfigProtocol": ("general_manager.search.config", "SearchConfigProtocol"),
    "SearchConfigSpec": ("general_manager.search.config", "SearchConfigSpec"),
    "SearchChange": ("general_manager.search.config", "SearchChange"),
    "SearchInvalidationRule": (
        "general_manager.search.config",
        "SearchInvalidationRule",
    ),
    "resolve_search_config": (
        "general_manager.search.config",
        "resolve_search_config",
    ),
    "iter_index_names": ("general_manager.search.config", "iter_index_names"),
    "SearchBackend": ("general_manager.search.backend", "SearchBackend"),
    "SearchBackendError": ("general_manager.search.backend", "SearchBackendError"),
    "SearchBackendClientMissingError": (
        "general_manager.search.backend",
        "SearchBackendClientMissingError",
    ),
    "SearchBackendNotConfiguredError": (
        "general_manager.search.backend",
        "SearchBackendNotConfiguredError",
    ),
    "SearchBackendNotImplementedError": (
        "general_manager.search.backend",
        "SearchBackendNotImplementedError",
    ),
    "SearchDocument": ("general_manager.search.backend", "SearchDocument"),
    "SearchHit": ("general_manager.search.backend", "SearchHit"),
    "SearchResult": ("general_manager.search.backend", "SearchResult"),
    "SearchIndexer": ("general_manager.search.indexer", "SearchIndexer"),
    "configure_search_backend": (
        "general_manager.search.backend_registry",
        "configure_search_backend",
    ),
    "configure_search_backend_from_settings": (
        "general_manager.search.backend_registry",
        "configure_search_backend_from_settings",
    ),
    "get_search_backend": (
        "general_manager.search.backend_registry",
        "get_search_backend",
    ),
    "DevSearchBackend": ("general_manager.search.backends.dev", "DevSearchBackend"),
    "MeilisearchBackend": (
        "general_manager.search.backends.meilisearch",
        "MeilisearchBackend",
    ),
    "TypesenseBackend": (
        "general_manager.search.backends.typesense",
        "TypesenseBackend",
    ),
    "OpenSearchBackend": (
        "general_manager.search.backends.opensearch",
        "OpenSearchBackend",
    ),
}


EXPORT_REGISTRY: Mapping[str, LazyExportMap] = {
    "general_manager": GENERAL_MANAGER_EXPORTS,
    "general_manager.api": API_EXPORTS,
    "general_manager.factory": FACTORY_EXPORTS,
    "general_manager.measurement": MEASUREMENT_EXPORTS,
    "general_manager.dataframes": DATAFRAME_EXPORTS,
    "general_manager.utils": UTILS_EXPORTS,
    "general_manager.permission": PERMISSION_EXPORTS,
    "general_manager.interface": INTERFACE_EXPORTS,
    "general_manager.cache": CACHE_EXPORTS,
    "general_manager.bucket": BUCKET_EXPORTS,
    "general_manager.manager": MANAGER_EXPORTS,
    "general_manager.rule": RULE_EXPORTS,
    "general_manager.search": SEARCH_EXPORTS,
}
