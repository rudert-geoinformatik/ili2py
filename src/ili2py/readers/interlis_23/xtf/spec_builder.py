"""
The class specs of INTERLIS 2.3, see `readers.xtf.spec_builder`.
"""

from typing import Any

from ili2py.interfaces.interlis import interlis_23
from ili2py.readers.xtf.spec_base import Place
from ili2py.readers.xtf.spec_builder import SpecBuilder
from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec
from ili2py.writers.py.python_structure import Attribute, Choice, Class, Enumeration, Module


class Ili23SpecBuilder(SpecBuilder):
    """
    The classes of an INTERLIS 2.3 XTF. 2.3 keeps everything in its one namespace, writes the
    transfer elements in capitals, names the elements by their qualified (and translated)
    name and knows the attributes of incremental transfers on every object
    (ili2-refman_2006-04-13_d.pdf, chapter 3). MULTI geometries do not exist yet.
    """

    ili_version = "2.3"
    namespace_map = interlis_23.namespace_map
    base_url = interlis_23.base_url
    geometry_namespace = interlis_23.namespace_map["ili"]
    reference_names = ("Ref", "XmlBlBoxType", "BinBlBoxType", "Oid")
    bin_bl_box_name = "BinBlBox"

    @staticmethod
    def transfer_name(name: str) -> str:
        return name.upper()

    @staticmethod
    def element_tag(name: str) -> str | None:
        return name.upper()

    def choice(self, item: Choice) -> ChoiceSpec:
        return ChoiceSpec(item.tag, item.type_reference, self.ili_namespace)

    def reference_classes(self, place: Place) -> None:
        namespace = self.ili_namespace
        ref, _ = self.declare("Ref", place, meta={"namespace": namespace, "name": "REF"})
        ref.fields = [FieldSpec.attribute("ref", "REF")]
        oid, _ = self.declare(
            "Oid",
            place,
            meta={"namespace": namespace},
            doc="Value of an attribute of an OID type, INTERLIS 2.3 encodes it as "
            '<attr OID="..."/>',
        )
        oid.fields = [FieldSpec.attribute("oid", "OID")]
        self.declare("BinBlBox", place, kind="class", bases=["bytes"])
        # the bytes are wrapped in an element of their own
        box, _ = self.declare("BinBlBoxType", place, meta={"namespace": namespace})
        box.fields = [
            FieldSpec.element("BINBLBOX", None, "BinBlBox", namespace, required=True)
        ]
        # the XML is wrapped in an element of its own as well
        xml_content, _ = self.declare("XmlBlBox", place, meta={"namespace": namespace})
        xml_content.fields = [FieldSpec.wildcard("content")]
        xml_box, _ = self.declare("XmlBlBoxType", place, meta={"namespace": namespace})
        xml_box.fields = [
            FieldSpec.element("XMLBLBOX", None, "XmlBlBox", namespace, required=True)
        ]

    def model_fields(self) -> list[FieldSpec]:
        return [FieldSpec.attribute(name, name.upper()) for name in ["name", "version", "uri"]]

    def header(self, header: ClassSpec, place: Place) -> None:
        """The HEADERSECTION as ili2c has it (XSDGenerator), with ALIAS and OIDSPACES."""
        namespace = self.ili_namespace
        header.doc = "The HEADERSECTION of INTERLIS 2.3, structure as in ili2c (XSDGenerator)."
        header.fields += [
            FieldSpec.element(name, tag, f"{annotation} | None", namespace)
            for name, annotation, tag in [
                ("alias", "AliasType", "ALIAS"),
                ("oid_spaces", "OidSpacesType", "OIDSPACES"),
                ("comment", "str", "COMMENT"),
            ]
        ]
        header.fields += [
            FieldSpec.attribute(name, name.upper()) for name in ["sender", "version"]
        ]

    def header_classes(self, place: Place) -> None:
        """The classes of ALIAS and OIDSPACES."""
        namespace = self.ili_namespace

        def attribute(name: str, tag: str) -> FieldSpec:
            return FieldSpec.attribute(name, tag)

        def declare(name: str) -> ClassSpec:
            return self.declare(name, place)[0]

        declare("TagEntry").fields = [
            attribute("from_value", "FROM"),
            attribute("to_value", "TO"),
        ]
        declare("ValEntry").fields = [
            attribute("tag", "TAG"),
            attribute("attr", "ATTR"),
            attribute("from_value", "FROM"),
            attribute("to_value", "TO"),
        ]
        declare("DelEntry").fields = [attribute("tag", "TAG"), attribute("attr", "ATTR")]
        entries = [
            ChoiceSpec(name.upper(), name, namespace)
            for name in ["TagEntry", "ValEntry", "DelEntry"]
        ]
        declare("EntriesType").fields = [
            FieldSpec.elements("choice", "list[TagEntry | ValEntry | DelEntry]", entries),
            attribute("for_value", "FOR"),
        ]
        declare("AliasType").fields = [
            FieldSpec.element(
                "entries", "ENTRIES", "list[EntriesType]", namespace, multiple=True
            )
        ]
        declare("OidSpace").fields = [
            attribute("name", "NAME"),
            attribute("oid_domain", "OIDDOMAIN"),
        ]
        declare("OidSpacesType").fields = [
            FieldSpec.element(
                "oid_spaces", "OIDSPACE", "list[OidSpace]", namespace, multiple=True
            )
        ]

    def basket_name(self, module: Module) -> str:
        return module.tag

    def basket_attributes(self) -> list[FieldSpec]:
        # basket attributes as in ili2c (XSDGenerator)
        return [
            FieldSpec.attribute(name, tag)
            for name, tag in [
                ("bid", "BID"),
                ("topics", "TOPICS"),
                ("kind", "KIND"),
                ("start_state", "STARTSTATE"),
                ("end_state", "ENDSTATE"),
                ("consistency", "CONSISTENCY"),
            ]
        ]

    def member_value(self, enumeration: Enumeration, value: str) -> str:
        # the values of a translated model are in the translated language
        return enumeration.value_tags.get(value, value)

    def surface_boundary(
        self, class_name: str, coord_type_name: str, meta_attributes: dict, place: Place
    ) -> str:
        """
        One class for all boundaries, named SURFACE in the XTF, each BOUNDARY holds one or
        more polylines which follow each other along the ring (refman 2.3, 3.3.11.13).
        """
        namespace = self.geometry_namespace
        boundary_class_name = f"{class_name}BOUNDARY"
        polyline_class_name = f"{class_name}POLYLINE"
        boundary, body = self.declare(
            boundary_class_name, place, meta={"namespace": namespace, "name": "SURFACE"}
        )
        ring, ring_body = self.declare(
            polyline_class_name, body, meta={"namespace": namespace}, access="ring"
        )
        self.segment(coord_type_name, ring_body)
        ring.fields = [
            # not `polylines`, a ring is no multi polyline (`MultiPolylineAccess`)
            FieldSpec.element(
                "parts",
                self.element_tag("polyline"),
                "list[Segment]",
                namespace,
                multiple=True,
                interlis={"meta_attributes": {}, "translations": {}},
            )
        ]
        boundary.fields = [
            FieldSpec.elements(
                "boundaries",
                f"list[{polyline_class_name}]",
                [ChoiceSpec("BOUNDARY", polyline_class_name, namespace)],
                interlis={"meta_attributes": {}, "translations": {}},
            )
        ]
        return boundary_class_name

    def class_meta(self, definition: Class, package_name: str) -> dict[str, str]:
        return {"name": definition.tag, "namespace": self.ili_namespace}

    def tid_field(
        self, name: str | None, annotation: str, interlis: dict[str, Any]
    ) -> FieldSpec:
        return FieldSpec.attribute(
            name or "TID", "TID", annotation=annotation, interlis=interlis
        )

    def transfer_attributes(self, definition: Class) -> list[FieldSpec]:
        """The object attributes of incremental and inconsistent transfers as in ili2c."""
        if definition.kind not in ["Class", "Association", "View"]:
            return []
        return [
            FieldSpec.attribute(
                name,
                name,
                interlis={
                    "meta_attributes": {},
                    "type_restrictions": None,
                    "translations": {},
                },
            )
            for name in ["BID", "OPERATION", "CONSISTENCY"]
        ]

    def attribute_types(self, attribute: Attribute) -> list[str]:
        # 2.3 encodes the value of an OID type as <attr OID="..."/>
        return ["Oid"] if attribute.is_oid_type else super().attribute_types(attribute)

    def attribute_xml(self, attribute: Attribute) -> tuple[str, str, str | None]:
        # the tag is written when the python name differs, a keyword or a translated model
        tag = attribute.tag if attribute.tag != self.field_name(attribute) else None
        return "Element", self.ili_namespace, tag
