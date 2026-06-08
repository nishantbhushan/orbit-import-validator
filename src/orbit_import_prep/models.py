from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ArtifactType(str, Enum):
    REPORT = "report"
    DOMAIN = "domain"


class ObjectKey(BaseModel):
    object_type: str
    description: str
    raw_value: str | None = None
    object_type_code: str | None = None
    object_name: str | None = None
    xml_hierarchy: list[str] = Field(default_factory=list)

    @property
    def comparison_key(self) -> str:
        if self.raw_value:
            return self.raw_value.strip().upper()
        return f"{self.object_type.strip().upper()}::{self.description.strip().upper()}"

    @property
    def xml_hierarchy_display(self) -> str:
        return " > ".join(self.xml_hierarchy)


class OracleConnectionInfo(BaseModel):
    host: str
    port: int
    service_name: str | None = None
    sid: str | None = None
    username: str
    password: str
    schema_name: str
    oracle_client_lib_dir: str | None = None


class OrbArtifact(BaseModel):
    path: str
    artifact_type: ArtifactType | None = None
    xml_name: str
    xml_bytes: bytes
    object_keys: list[ObjectKey] = Field(default_factory=list)


class ExistingObject(BaseModel):
    object_key: ObjectKey
    database_id: str | None = None
    parent_id: str | None = None
    database_obj_type: str | None = None
    database_name: str | None = None
    database_root_obj_key: str | None = None
    database_hierarchy: list[str] = Field(default_factory=list)

    @property
    def database_hierarchy_display(self) -> str:
        return " > ".join(self.database_hierarchy)


class ValidationIssue(BaseModel):
    code: str
    message: str
    object_key: ObjectKey | None = None


class ValidationResult(BaseModel):
    artifact_path: str
    artifact_type: ArtifactType
    total_object_keys: int
    matched_object_keys: list[ExistingObject] = Field(default_factory=list)
    missing_object_keys: list[ObjectKey] = Field(default_factory=list)
    conflicting_object_keys: list[ExistingObject] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues
