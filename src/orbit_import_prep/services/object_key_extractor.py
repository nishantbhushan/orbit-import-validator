from __future__ import annotations

from collections import OrderedDict
import xml.etree.ElementTree as ET

from orbit_import_prep.models import ObjectKey, OrbArtifact


class ObjectKeyExtractor:
    def extract(self, artifact: OrbArtifact) -> list[ObjectKey]:
        root = ET.fromstring(artifact.xml_bytes)
        if root.tag.strip().lower() == "report":
            return self._extract_report_dependencies(root)

        extracted: OrderedDict[str, ObjectKey] = OrderedDict()
        self._walk_node(root, [], extracted)
        return list(extracted.values())

    def _extract_report_dependencies(self, root: ET.Element) -> list[ObjectKey]:
        extracted: OrderedDict[str, ObjectKey] = OrderedDict()
        self._walk_report_node(root, None, [], extracted)
        return list(extracted.values())

    def _walk_node(
        self,
        node: ET.Element,
        parent_hierarchy: list[str],
        extracted: OrderedDict[str, ObjectKey],
    ) -> None:
        obj_type_code = self._clean(node.findtext("ObjType")) or self._clean(node.findtext("objType"))
        raw_object_key = self._clean(node.findtext("objectKey"))

        current_hierarchy = parent_hierarchy
        if obj_type_code and raw_object_key:
            object_type = node.tag.strip()
            description = (
                self._clean(node.findtext("./properties/description/localeStringMap/en"))
                or self._clean(node.findtext("./properties/name/localeStringMap/en"))
                or raw_object_key
            )
            object_name = self._clean(node.findtext("./properties/name/localeStringMap/en"))
            hierarchy_label = self._build_hierarchy_label(object_type, object_name, description, raw_object_key)
            current_hierarchy = [*parent_hierarchy, hierarchy_label]

            object_key = ObjectKey(
                object_type=object_type,
                description=description,
                raw_value=raw_object_key,
                object_type_code=obj_type_code,
                object_name=object_name,
                xml_hierarchy=current_hierarchy,
            )
            extracted[object_key.comparison_key] = object_key

        for child in node:
            if child.tag == "properties":
                continue
            self._walk_node(child, current_hierarchy, extracted)

    def _walk_report_node(
        self,
        node: ET.Element,
        parent_node: ET.Element | None,
        parent_hierarchy: list[str],
        extracted: OrderedDict[str, ObjectKey],
    ) -> None:
        current_hierarchy = parent_hierarchy
        node_label = self._build_report_node_label(node)
        if node_label:
            current_hierarchy = [*parent_hierarchy, node_label]

        if node.tag == "inheritedMetaObjectKey":
            raw_object_key = self._clean(node.text)
            if raw_object_key:
                self._add_report_dependency(
                    extracted=extracted,
                    dependency_type="inheritedMetaObjectKey",
                    owner_node=parent_node,
                    raw_object_key=raw_object_key,
                    xml_hierarchy=[*current_hierarchy, f"inheritedMetaObjectKey ({raw_object_key})"],
                )
            return

        if node.tag in {"category", "logicalColumn"}:
            raw_object_key = self._clean(node.findtext("objectKey"))
            if raw_object_key:
                self._add_report_dependency(
                    extracted=extracted,
                    dependency_type=node.tag,
                    owner_node=parent_node,
                    raw_object_key=raw_object_key,
                    xml_hierarchy=[*current_hierarchy, f"{node.tag} ({raw_object_key})"],
                )

        for child in node:
            if node.tag in {"category", "logicalColumn"} and child.tag == "objectKey":
                continue
            self._walk_report_node(child, node, current_hierarchy, extracted)

    def _add_report_dependency(
        self,
        extracted: OrderedDict[str, ObjectKey],
        dependency_type: str,
        owner_node: ET.Element | None,
        raw_object_key: str,
        xml_hierarchy: list[str],
    ) -> None:
        owner_name = self._extract_report_owner_name(owner_node)
        description = owner_name or raw_object_key
        object_key = ObjectKey(
            object_type=dependency_type,
            description=description,
            raw_value=raw_object_key,
            object_name=owner_name,
            xml_hierarchy=xml_hierarchy,
        )
        extracted[object_key.comparison_key] = object_key

    def _extract_report_owner_name(self, node: ET.Element | None) -> str | None:
        if node is None:
            return None
        return (
            self._clean(node.findtext("name"))
            or self._clean(node.findtext("./properties/name/localeStringMap/en"))
            or self._clean(node.findtext("./properties/description/localeStringMap/en"))
        )

    def _build_report_node_label(self, node: ET.Element) -> str | None:
        tag = node.tag.strip()
        if tag == "properties":
            return None

        if tag in {"Report", "report"}:
            report_name = self._clean(node.findtext("name")) or self._clean(
                node.findtext("./properties/name/localeStringMap/en")
            )
            object_key = self._clean(node.findtext("objectKey"))
            if report_name or object_key:
                return f"report[{report_name or object_key}] ({object_key or ''})".strip()
            return "report"

        if self._clean(node.findtext("objType")) or self._clean(node.findtext("ObjType")):
            object_key = self._clean(node.findtext("objectKey"))
            object_name = self._extract_report_owner_name(node)
            return f"{tag}[{object_name or object_key or tag}] ({object_key or ''})".strip()

        if tag in {"columns", "parameters", "conditions", "rcol", "category", "logicalColumn", "folder"}:
            object_name = self._extract_report_owner_name(node)
            return f"{tag}[{object_name or tag}]"

        return None

    @staticmethod
    def _build_hierarchy_label(
        object_type: str,
        object_name: str | None,
        description: str,
        raw_object_key: str,
    ) -> str:
        name_or_description = object_name or description
        return f"{object_type}[{name_or_description}] ({raw_object_key})"

    @staticmethod
    def _clean(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
