from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

from orbit_import_prep.models import ArtifactType, OrbArtifact
import xml.etree.ElementTree as ET


class OrbReader:
    def read(self, orb_file: Path) -> OrbArtifact:
        with ZipFile(orb_file) as archive:
            xml_names = [name for name in archive.namelist() if name.lower().endswith(".xml")]
            if not xml_names:
                raise ValueError(f"No XML payload found in {orb_file}")
            if len(xml_names) > 1:
                raise ValueError(f"Expected a single XML payload in {orb_file}, found {len(xml_names)}")

            xml_name = xml_names[0]
            xml_bytes = archive.read(xml_name)

        root = ET.fromstring(xml_bytes)
        artifact_type = self._infer_artifact_type(root.tag)

        return OrbArtifact(
            path=str(orb_file),
            artifact_type=artifact_type,
            xml_name=xml_name,
            xml_bytes=xml_bytes,
        )

    def _infer_artifact_type(self, root_tag: str) -> ArtifactType:
        normalized = root_tag.strip().lower()
        if normalized == "domain":
            return ArtifactType.DOMAIN
        if normalized == "report":
            return ArtifactType.REPORT
        raise ValueError(f"Unsupported Orbit root tag: {root_tag}")
