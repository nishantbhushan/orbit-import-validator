from __future__ import annotations

from abc import ABC, abstractmethod

from orbit_import_prep.models import ExistingObject, ObjectKey


class ObjectRepository(ABC):
    @abstractmethod
    def find_existing_objects(self, object_keys: list[ObjectKey]) -> list[ExistingObject]:
        """Return existing target-database objects matching the given Orbit object keys."""
