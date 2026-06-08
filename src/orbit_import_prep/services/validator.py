from __future__ import annotations

from pathlib import Path
from time import perf_counter
from typing import Callable

from orbit_import_prep.models import ArtifactType, ExistingObject, ObjectKey, ValidationIssue, ValidationResult
from orbit_import_prep.repositories.base import ObjectRepository
from orbit_import_prep.services.object_key_extractor import ObjectKeyExtractor
from orbit_import_prep.services.orb_reader import OrbReader


ProgressCallback = Callable[[int, int, str, float], None]


class ImportValidator:
    def __init__(
        self,
        reader: OrbReader,
        extractor: ObjectKeyExtractor,
        repository: ObjectRepository,
    ) -> None:
        self.reader = reader
        self.extractor = extractor
        self.repository = repository

    def validate(self, orb_file: Path, artifact_type: ArtifactType | None) -> ValidationResult:
        return self.validate_with_progress(
            orb_file=orb_file,
            artifact_type=artifact_type,
            progress_callback=None,
            replace_domain=False,
        )

    def validate_with_progress(
        self,
        orb_file: Path,
        artifact_type: ArtifactType | None,
        progress_callback: ProgressCallback | None,
        replace_domain: bool,
    ) -> ValidationResult:
        total_stages = 5
        artifact = self._run_stage(
            progress_callback,
            1,
            total_stages,
            "Reading .orb archive and XML payload",
            lambda: self.reader.read(orb_file),
        )

        def determine_artifact_type() -> None:
            artifact.artifact_type = artifact_type or artifact.artifact_type

        self._run_stage(
            progress_callback,
            2,
            total_stages,
            "Determining artifact type",
            determine_artifact_type,
        )
        if artifact.artifact_type is None:
            raise ValueError("Artifact type could not be determined")

        artifact.object_keys = self._run_stage(
            progress_callback,
            3,
            total_stages,
            "Extracting object keys and XML hierarchy",
            lambda: self.extractor.extract(artifact),
        )

        existing_objects = self._run_stage(
            progress_callback,
            4,
            total_stages,
            "Querying Oracle for existing objects and hierarchy",
            lambda: self.repository.find_existing_objects(artifact.object_keys),
        )
        existing_map = {item.object_key.comparison_key: item for item in existing_objects}

        matched = []
        missing = []
        conflicts = []
        issues = []

        def evaluate_checks() -> None:
            if artifact.artifact_type is ArtifactType.REPORT:
                for object_key in artifact.object_keys:
                    existing = existing_map.get(object_key.comparison_key)
                    if existing:
                        matched.append(existing)
                    else:
                        missing.append(object_key)
                        issues.append(
                            ValidationIssue(
                                code="MISSING_DEPENDENCY",
                                message=(
                                    f"Missing dependency: {object_key.object_type} / "
                                    f"{object_key.description} / {object_key.raw_value} / "
                                    f"XML path: {object_key.xml_hierarchy_display}"
                                ),
                                object_key=object_key,
                            )
                        )

            elif artifact.artifact_type is ArtifactType.DOMAIN:
                artifact_root_obj_key = self._get_artifact_root_obj_key(artifact.object_keys)
                for object_key in artifact.object_keys:
                    existing = existing_map.get(object_key.comparison_key)
                    if existing:
                        if replace_domain and artifact_root_obj_key and self._is_same_root_domain(
                            existing,
                            artifact_root_obj_key,
                        ):
                            matched.append(existing)
                            continue
                        conflicts.append(existing)
                        issues.append(
                            ValidationIssue(
                                code="OBJECT_ALREADY_EXISTS",
                                message=(
                                    f"Object already exists: {object_key.object_type} / "
                                    f"{object_key.description} / {object_key.raw_value} / "
                                    f"XML path: {object_key.xml_hierarchy_display}"
                                ),
                                object_key=object_key,
                            )
                        )

        self._run_stage(
            progress_callback,
            5,
            total_stages,
            "Evaluating import checks",
            evaluate_checks,
        )

        return ValidationResult(
            artifact_path=str(orb_file),
            artifact_type=artifact.artifact_type,
            total_object_keys=len(artifact.object_keys),
            matched_object_keys=matched,
            missing_object_keys=missing,
            conflicting_object_keys=conflicts,
            issues=issues,
        )

    @staticmethod
    def _report_progress(
        progress_callback: ProgressCallback | None,
        stage_number: int,
        total_stages: int,
        message: str,
        elapsed_seconds: float,
    ) -> None:
        if progress_callback is not None:
            progress_callback(stage_number, total_stages, message, elapsed_seconds)

    def _run_stage(
        self,
        progress_callback: ProgressCallback | None,
        stage_number: int,
        total_stages: int,
        message: str,
        func,
    ):
        started_at = perf_counter()
        result = func()
        elapsed_seconds = perf_counter() - started_at
        self._report_progress(progress_callback, stage_number, total_stages, message, elapsed_seconds)
        return result

    @staticmethod
    def _get_artifact_root_obj_key(object_keys: list[ObjectKey]) -> str | None:
        for object_key in object_keys:
            if object_key.object_type_code == "1" and object_key.raw_value:
                return object_key.raw_value.strip().upper()
        for object_key in object_keys:
            if len(object_key.xml_hierarchy) == 1 and object_key.raw_value:
                return object_key.raw_value.strip().upper()
        return None

    @staticmethod
    def _is_same_root_domain(existing: ExistingObject, artifact_root_obj_key: str) -> bool:
        if not existing.database_root_obj_key:
            return False
        return existing.database_root_obj_key.strip().upper() == artifact_root_obj_key
