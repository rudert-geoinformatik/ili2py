"""
The specs of the geometry definitions, the coord types and the line types with their
segments, polylines and surfaces (`definitions/coord_types.jinja2`,
`definitions/line_types.jinja2` and `definitions/line_types/*.jinja2`). See `spec_base` for
how the builders stack.
"""

from abc import abstractmethod
from typing import Any

from ili2py.readers.xtf.spec_base import BaseSpecBuilder, Place
from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec
from ili2py.writers.py.python_structure import CoordType, LineType


class GeometrySpecBuilder(BaseSpecBuilder):
    """
    Builds the geometry classes. The classes between a surface and its polylines differ
    between the transfer versions, so the versions tell them (`surface_boundary`).
    """

    # the remark of the arc classes, `definitions/coord_types.jinja2`
    ARC_REMARK = "This is an intermediate class which simplifies parsing of XTF later."

    @abstractmethod
    def surface_boundary(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> str:
        """
        The classes between a surface and its polylines.

        Returns:
            The name of the class the surface field holds.
        """

    # definitions/coord_types.jinja2

    def coord_types(self, definitions: list[CoordType], place: Place) -> None:
        """
        Four classes per coord type, as the template renders them: `<C>Type` holding the axes,
        `<C>` the COORD itself, `<C>ARCType` and `<C>ARC` the end point of an arc. The arc
        extends the axes, so a vertex answers the same whether it ends a straight or an arc.

        Args:
            definitions: The coord types.
            place: Where the classes are defined.
        """
        namespace = self.geometry_namespace
        no_metadata: dict[str, Any] = {
            "meta_attributes": {},
            "type_restrictions": {},
            "translations": {},
        }
        for coord_type in definitions:
            name = coord_type.name
            axes, _ = self.declare(f"{name}Type", place, access="axes")
            for attribute in coord_type.attributes:
                interlis: dict[str, Any] = {
                    "meta_attributes": self.meta_attributes(attribute.meta_attributes),
                    "translations": attribute.translations,
                }
                if attribute.type_restrictions:
                    interlis["type_restrictions"] = attribute.type_restrictions
                axis = FieldSpec.element(
                    attribute.name.lower(),
                    self.element_tag(attribute.name.lower()),
                    f"{' | '.join(attribute.types)} | None",
                    namespace,
                    interlis=interlis,
                )
                axis.comment = attribute.reference_system or None
                axes.fields.append(axis)
            axes.class_variables = {
                "axes": tuple(field_spec.name for field_spec in axes.fields),
                "coord_type": coord_type.identifier,
            }

            coord, _ = self.declare(
                name,
                place,
                oid=coord_type.identifier,
                meta={"namespace": namespace},
                remark="\n".join(coord_type.doc) or None,
                access="coord",
            )
            coord.fields = [
                FieldSpec.element(
                    "coord",
                    self.element_tag("coord"),
                    f"{name}Type | None",
                    namespace,
                    interlis={"translations": {}},
                )
            ]
            coord.properties = [
                self.metadata_property(
                    oid=coord_type.identifier,
                    kind="CoordType",
                    meta_attributes=self.meta_attributes(coord_type.meta_attributes),
                    translations=coord_type.translations,
                )
            ]

            arc_type, _ = self.declare(
                f"{name}ARCType",
                place,
                bases=[f"{name}Type"],
                meta={"namespace": namespace},
                remark=self.ARC_REMARK,
                access="arc",
            )
            arc_type.fields = [
                FieldSpec.element(
                    arc_point,
                    self.element_tag(arc_point),
                    "float | None",
                    namespace,
                    interlis=dict(no_metadata),
                )
                for arc_point in ["a1", "a2", "r"]
            ]
            arc, _ = self.declare(
                f"{name}ARC", place, meta={"namespace": namespace}, remark=self.ARC_REMARK
            )
            arc.fields = [
                FieldSpec.element(
                    "arc",
                    self.element_tag("arc"),
                    f"{name}ARCType | None",
                    namespace,
                    interlis=dict(no_metadata),
                )
            ]

    # definitions/line_types.jinja2 and definitions/line_types/*.jinja2

    def line_types(self, definitions: list[LineType], place: Place) -> None:
        """
        The classes of the line types, each one tells its `metadata` (straights, arcs, max
        overlap) so a value does not forget which LINE domain it belongs to.

        Args:
            definitions: The line types.
            place: Where the classes are defined.
        """
        for line_type in definitions:
            spec = self.line_type(line_type, place)
            if spec is None:
                continue
            spec.oid = line_type.identifier
            spec.remark = "\n".join(line_type.doc) or None
            spec.properties.append(
                self.metadata_property(
                    oid=line_type.identifier,
                    kind="LineType",
                    meta_attributes=self.meta_attributes(line_type.meta_attributes),
                    max_overlap=line_type.max_overlap,
                    straights=line_type.straights,
                    arcs=line_type.arcs,
                    translations=line_type.translations,
                )
            )

    def line_type(self, line_type: LineType, place: Place) -> ClassSpec | None:
        """
        The class of a line type, None for a kind which is not rendered.

        Args:
            line_type: The line type.
            place: Where the class is defined.

        Returns:
            The spec of the class.
        """
        attribute = line_type.attribute
        assert attribute is not None
        arguments = (
            line_type.name,
            attribute.types[0],
            self.meta_attributes(attribute.meta_attributes),
            place,
        )
        line_form = attribute.name.upper()
        if line_form in ["POLYLINE", "DIRECTEDPOLYLINE"]:
            return self.polyline(*arguments)
        if line_form in ["SURFACE", "AREA"]:
            return self.surface(*arguments)
        return None

    def segment(self, coord_type_name: str, place: Place) -> ClassSpec:
        """
        The `Segment` nested in a polyline, the vertices with straight and arc end points
        mixed in the order of the XTF.

        Args:
            coord_type_name: The coord type of the vertices, `Any` if the model leaves it open.
            place: The body of the polyline class.

        Returns:
            The spec of the segment.
        """
        namespace = self.geometry_namespace
        if coord_type_name == "Any":
            coord_type, arc_type, vertex_types = "Any", "Any", "Any"
        else:
            coord_type, arc_type = f"{coord_type_name}Type", f"{coord_type_name}ARCType"
            vertex_types = f"{coord_type} | {arc_type}"
        choices = [
            ChoiceSpec(self.transfer_name("coord"), coord_type, namespace),
            ChoiceSpec(self.transfer_name("arc"), arc_type, namespace),
        ]
        spec, _ = self.declare(
            "Segment", place, meta={"namespace": namespace}, access="segment"
        )
        spec.fields = [
            FieldSpec.elements(
                "vertices",
                f"list[{vertex_types}]",
                choices,
                interlis={"meta_attributes": {}, "translations": {}},
            )
        ]
        return spec

    def polyline(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> ClassSpec:
        """
        A POLYLINE or DIRECTED POLYLINE, it holds its `Segment` in the field `polyline`.

        Args:
            class_name: The name of the line type class.
            coord_type_name: The coord type of the vertices.
            meta_attributes: The meta attributes of the line attribute.
            place: Where the class is defined.

        Returns:
            The spec of the polyline.
        """
        namespace = self.geometry_namespace
        spec, body = self.declare(
            class_name, place, meta={"namespace": namespace}, access="polyline"
        )
        self.segment(coord_type_name, body)
        spec.fields = [
            FieldSpec.element(
                "polyline",
                self.element_tag("polyline"),
                "Segment | None",
                namespace,
                interlis={"meta_attributes": meta_attributes, "translations": {}},
            )
        ]
        return spec

    def surface(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> ClassSpec:
        """
        A SURFACE or AREA, the classes down to its polylines are left to the transfer version
        (`surface_boundary`).

        Args:
            class_name: The name of the line type class.
            coord_type_name: The coord type of the vertices.
            meta_attributes: The meta attributes of the line attribute.
            place: Where the class is defined.

        Returns:
            The spec of the surface.
        """
        namespace = self.geometry_namespace
        spec, body = self.declare(
            class_name, place, meta={"namespace": namespace}, access="surface"
        )
        boundary_class_name = self.surface_boundary(
            class_name, coord_type_name, meta_attributes, body
        )
        spec.fields = [
            FieldSpec.element(
                "surface",
                self.element_tag("surface"),
                f"{boundary_class_name} | None",
                namespace,
                interlis={"meta_attributes": meta_attributes, "translations": {}},
            )
        ]
        return spec
