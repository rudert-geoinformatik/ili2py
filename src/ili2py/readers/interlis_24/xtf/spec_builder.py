"""
The class specs of INTERLIS 2.4, see `readers.xtf.spec_builder`.
"""

from typing import Any

from ili2py.interfaces.interlis import interlis_24
from ili2py.readers.xtf.spec_base import Place
from ili2py.readers.xtf.spec_builder import SpecBuilder
from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec
from ili2py.writers.py.python_structure import (
    Attribute,
    Choice,
    Class,
    Enumeration,
    LineType,
    Module,
)
from ili2py.writers.py.render import reserved_python_key_words


class Ili24SpecBuilder(SpecBuilder):
    """
    The classes of an INTERLIS 2.4 XTF. 2.4 gives every model a namespace of its own, moved
    the geometry into the geom namespace, writes in lower case and learned MULTI geometries.
    """

    ili_version = "2.4"
    namespace_map = interlis_24.namespace_map
    base_url = interlis_24.base_url
    geometry_namespace = interlis_24.namespace_map["geom"]
    reference_names = ("Ref", "XmlBlBoxType", "BinBlBoxType")
    bin_bl_box_name = "BinBlBoxType"

    @staticmethod
    def transfer_name(name: str) -> str:
        return name

    @staticmethod
    def element_tag(name: str) -> str | None:
        return None

    def model_namespace(self, model_name: str | None) -> str:
        return f"{self.base_url}/{model_name}"

    def choice(self, item: Choice) -> ChoiceSpec:
        return ChoiceSpec(
            item.name, item.type_reference, self.model_namespace(item.model_name)
        )

    def reference_classes(self, place: Place) -> None:
        namespace = self.ili_namespace
        ref, _ = self.declare("Ref", place, meta={"namespace": namespace})
        ref.fields = [FieldSpec.attribute("ref", None, namespace)]
        # the bytes are the value of the element itself
        self.declare("BinBlBoxType", place, kind="class", bases=["bytes"])

    def model_fields(self) -> list[FieldSpec]:
        return [FieldSpec("name", "str | None", "Text")]

    def header(self, header: ClassSpec, place: Place) -> None:
        header.fields += [
            FieldSpec.element(name, None, "str | None", self.ili_namespace)
            for name in ["sender", "version", "comment"]
        ]

    def basket_name(self, module: Module) -> str:
        return module.name

    def basket_attributes(self) -> list[FieldSpec]:
        return [
            FieldSpec.attribute(name, None, self.ili_namespace) for name in ["bid", "kind"]
        ]

    def member_value(self, enumeration: Enumeration, value: str) -> str:
        # the values stay the ones of the original model, also in a translated one
        return value

    def line_type(self, line_type: LineType, place: Place) -> ClassSpec | None:
        """The MULTI line types on top of the ones of `SpecBuilder.line_type`."""
        attribute = line_type.attribute
        if not (line_type.multi and attribute):
            return super().line_type(line_type, place)
        arguments = (
            line_type.name,
            attribute.types[0],
            self.meta_attributes(attribute.meta_attributes),
            place,
        )
        line_form = attribute.name.upper()
        if line_form in ["POLYLINE", "DIRECTEDPOLYLINE"]:
            return self.multi_polyline(*arguments)
        if line_form in ["SURFACE", "AREA"]:
            return self.multi_surface(*arguments)
        return None

    def multi_polyline(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> ClassSpec:
        """
        A MULTIPOLYLINE, its `Polylines` hold one `Segment` per part.

        Args:
            class_name: The name of the line type class.
            coord_type_name: The coord type of the vertices.
            meta_attributes: The meta attributes of the line attribute.
            place: Where the class is defined.

        Returns:
            The spec of the multi polyline.
        """
        namespace = self.geometry_namespace
        spec, body = self.declare(
            class_name, place, meta={"namespace": namespace}, access="multi_polyline"
        )
        polylines, polylines_body = self.declare(
            "Polylines", body, meta={"namespace": namespace}
        )
        self.segment(coord_type_name, polylines_body)
        polylines.fields = [
            FieldSpec.elements(
                "parts",
                "list[Segment]",
                [ChoiceSpec("polyline", "Segment", namespace)],
                interlis={"translations": {}},
            )
        ]
        spec.fields = [
            FieldSpec.element(
                "multipolyline",
                None,
                "Polylines",
                namespace,
                interlis={"meta_attributes": meta_attributes, "translations": {}},
            )
        ]
        return spec

    def multi_surface(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> ClassSpec:
        """
        A MULTISURFACE or MULTIAREA, its `Surfaces` hold one surface per part, each one with
        the boundaries of `surface_boundary`.

        Args:
            class_name: The name of the line type class.
            coord_type_name: The coord type of the vertices.
            meta_attributes: The meta attributes of the line attribute.
            place: Where the class is defined.

        Returns:
            The spec of the multi surface.
        """
        namespace = self.geometry_namespace
        spec, body = self.declare(
            class_name, place, meta={"namespace": namespace}, access="multi_surface"
        )
        surfaces, surfaces_body = self.declare("Surfaces", body, meta={"namespace": namespace})
        boundary_class_name = self.surface_boundary(
            class_name, coord_type_name, meta_attributes, surfaces_body
        )
        surfaces.fields = [
            FieldSpec.elements(
                "parts",
                f"list[{boundary_class_name}]",
                [ChoiceSpec("surface", boundary_class_name, namespace)],
                interlis={"translations": {}},
            )
        ]
        spec.fields = [
            FieldSpec.element(
                "multisurface",
                None,
                "Surfaces",
                namespace,
                interlis={"meta_attributes": meta_attributes, "translations": {}},
            )
        ]
        return spec

    def surface_boundary(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> str:
        """
        The boundaries of a surface, the exterior and the interiors are classes of their own,
        xsdata picks the element name by the type.
        """
        namespace = self.geometry_namespace
        boundary_class_name = f"{class_name}Boundary"
        polyline_class_name = f"{class_name}Polyline"
        boundary, body = self.declare(
            boundary_class_name, place, meta={"namespace": namespace}
        )
        self.polyline(polyline_class_name, coord_type_name, meta_attributes, body)
        for suffix in ["Interior", "Exterior"]:
            self.declare(f"{polyline_class_name}{suffix}", body, bases=[polyline_class_name])
        boundary.fields = [
            FieldSpec.elements(
                "boundaries",
                f"list[{polyline_class_name}]",
                [
                    ChoiceSpec("exterior", f"{polyline_class_name}Exterior", namespace),
                    ChoiceSpec("interior", f"{polyline_class_name}Interior", namespace),
                ],
                interlis={"meta_attributes": {}, "translations": {}},
            )
        ]
        return boundary_class_name

    def class_meta(self, definition: Class, package_name: str) -> dict[str, str]:
        return {"namespace": self.model_namespace(package_name)}

    def tid_field(
        self, name: str | None, annotation: str, interlis: dict[str, Any]
    ) -> FieldSpec:
        return FieldSpec.attribute(
            name or "tid", "tid", self.ili_namespace, annotation, interlis=interlis
        )

    def field_name(self, attribute: Attribute) -> str:
        # python keywords get an underscore, the XML name stays the attribute name
        if attribute.name in reserved_python_key_words:
            return f"{attribute.name}_"
        return attribute.name

    def attribute_xml(self, attribute: Attribute) -> tuple[str, str, str | None]:
        # BAG/LIST OF of plain values holds them as text of the HOP element
        xml_type = "Text" if attribute.kind == "MVT" else "Element"
        namespace = self.model_namespace(attribute.namespace_package)
        if attribute.type_restrictions.get("type_related_type"):
            # the HOP attribute of a structure attribute is named by the structure
            return xml_type, namespace, attribute.identifier.split(".")[-1]
        return xml_type, namespace, attribute.name
