"""
The specs of the definitions of a package or module: domain types, enumerations and the
classes, structures and associations with their attributes. See `spec_base` for how the
builders stack.
"""

import keyword
from abc import abstractmethod
from typing import Any

from ili2py.readers.xtf.spec_base import Place
from ili2py.readers.xtf.spec_geometry import GeometrySpecBuilder
from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec, MemberSpec, PropertySpec
from ili2py.writers.py.python_structure import Attribute, Choice, Class, Enumeration, Module


class DefinitionSpecBuilder(GeometrySpecBuilder):
    """
    Builds the definitions in the order they depend on each other. How the objects and
    attributes are written in the XTF differs between the transfer versions, the versions
    tell it.
    """

    # the docstrings of the properties, the rendered and the runtime classes tell the same
    CONSTRAINTS_DOC = (
        "Delivers the {kind} constraints applying to this object.\n\n"
        "Returns:\n"
        "    The list of constraints as dict. They can be deserialized with the\n"
        "    corresponding classes."
    )
    GEOM_VALUES_DOC = (
        "Gives back a list of tuples which contain the name of the attribute and\n"
        "the corresponding value for {kind} like geometries.\n\n"
        "Returns:\n"
        "    Tuple, first element is the attribute name, second the geometry value."
    )
    GEOM_ATTRIBUTES_DOC = (
        "Delivers a list of attributes names which contain geometric information.\n\n"
        "Returns:\n"
        "    The list of geometry attribute names. Empty list when no geometry attributes "
        "at this class."
    )
    CONSTRAINT_KINDS = ["existence", "set", "simple", "unique"]

    # where the XTF of the transfer versions differs

    @abstractmethod
    def choice(self, item: Choice) -> ChoiceSpec:
        """
        The choice of a basket element, of a basket in the data section or of a structure in
        a structure attribute.
        """

    @abstractmethod
    def member_value(self, enumeration: Enumeration, value: str) -> str:
        """The value of an enumeration member in the XTF."""

    @abstractmethod
    def class_meta(self, definition: Class, package_name: str) -> dict[str, str]:
        """The `Meta` of a class, structure or association."""

    @abstractmethod
    def tid_field(
        self, name: str | None, annotation: str, interlis: dict[str, Any]
    ) -> FieldSpec:
        """
        The TID of an object.

        Args:
            name: The python name, None for the default of the transfer version.
            annotation: The type of the TID.
            interlis: The interlis metadata.
        """

    @abstractmethod
    def attribute_xml(self, attribute: Attribute) -> tuple[str, str, str | None]:
        """
        How an attribute is written in the XTF.

        Returns:
            The xsdata type, the namespace and the tag (None if it is the field name).
        """

    def transfer_attributes(self, definition: Class) -> list[FieldSpec]:
        """XML attributes of the objects besides the TID, none by default."""
        return []

    def attribute_types(self, attribute: Attribute) -> list[str]:
        """
        The types of the values of an attribute as the rendered code names them, the
        concrete structures if a structure has extensions.
        """
        if attribute.structures:
            return [item.type_reference for item in attribute.structures]
        return attribute.types

    def value_xml(self, attribute: Attribute) -> tuple[str, str | None, str | None]:
        """
        How the value of an attribute is written in the XTF. A structure with extensions is
        a choice of elements, the element tells the structure. Otherwise the transfer
        version tells it (`attribute_xml`).

        Returns:
            The xsdata type, the namespace and the tag (None if xsdata derives them).
        """
        if attribute.structures:
            return "Elements", None, None
        return self.attribute_xml(attribute)

    @staticmethod
    def field_name(attribute: Attribute) -> str:
        """
        The python name of the field of an attribute. A python keyword gets an underscore,
        the XML name stays the attribute name (both transfer versions). An attribute named
        `from` would not even let the class be created otherwise.

        Args:
            attribute: The attribute.

        Returns:
            The python name.
        """
        if keyword.iskeyword(attribute.name):
            return f"{attribute.name}_"
        return attribute.name

    # docs and properties

    @staticmethod
    def member_docstring(summary: str, section: str, members: str) -> str | None:
        """
        The docstring of a definition with a section listing its members, None if it is
        empty. It starts and ends with a line break, otherwise `inspect.cleandoc` would take
        the section line for the summary and dedent the members.
        """
        if not (summary or members):
            return None
        lines = [summary] if summary else []
        if summary and members:
            lines.append("")
        if members:
            lines.append(f"{section}:")
            lines += [f"    {line}" if line.strip() else line for line in members.split("\n")]
        return "\n" + "\n".join(lines) + "\n"

    def constraints_properties(self, definition: Any, with_doc: bool = True) -> list:
        """The four constraint properties, of a class or of a domain type (a dict)."""

        def constraints(kind: str) -> Any:
            name = f"{kind}_constraints"
            if isinstance(definition, dict):
                return definition[name]
            return getattr(definition, name)

        return [
            PropertySpec(
                f"{kind}_constraints",
                constraints(kind),
                self.CONSTRAINTS_DOC.format(kind=kind) if with_doc else None,
                annotation="list",
            )
            for kind in self.CONSTRAINT_KINDS
        ]

    def geom_properties(self, definition: Class) -> list[PropertySpec]:
        """
        The `geom_*` properties of a class. The rendered class lists the attributes in its
        source, here the property is told the attribute names and looks the values up on the
        object it is asked on.

        Args:
            definition: The class.

        Returns:
            The properties.
        """
        properties = [
            PropertySpec(
                f"geom_{kind}_like_attribute_values",
                doc=self.GEOM_VALUES_DOC.format(kind=kind),
                attributes=[
                    attribute.name
                    for attribute in getattr(definition, f"geom_{kind}_like_attributes")
                ],
                annotation="list[Tuple[str, Any]]",
            )
            for kind in ["point", "line", "polygon"]
        ]
        properties.append(
            PropertySpec(
                "geom_attributes",
                [attribute.name for attribute in definition.geom_attributes],
                self.GEOM_ATTRIBUTES_DOC,
                annotation="list[str]",
            )
        )
        return properties

    # packages and modules

    @classmethod
    def module_metadata(cls, container: Module) -> dict[str, Any]:
        """The `metadata` of a rendered package or module."""
        return {
            "interlis": {
                "meta_attributes": cls.meta_attributes(container.meta_attributes),
                "translations": container.translations,
            }
        }

    def all_definitions(self, container: Module, place: Place, package_name: str) -> None:
        """The definitions of a package or module, in the order they depend on each other."""
        self.domain_types(container.type_definitions, place)
        self.enumerations(container.enumerations, place)
        self.coord_types(container.coord_types, place)
        self.line_types(container.line_types, place)
        self.classes(container.classes, place, package_name)

    # domain types

    def domain_types(self, definitions: list[dict], place: Place) -> None:
        """
        The domain types, plain classes extending a python type (`str`, `int`, `float`) or
        another domain type. They carry the restrictions and constraints of the domain.

        Args:
            definitions: The domain types as the structure prepares them.
            place: Where the classes are defined.
        """
        for definition in definitions:
            spec, _ = self.declare(
                definition["name"],
                place,
                kind="class",
                oid=definition["oid"],
                bases=[definition["reference"]] if definition["reference"] else [],
            )
            spec.properties = [
                self.metadata_property(
                    oid=definition["oid"],
                    meta_attributes={},
                    type_restrictions=definition["restrictions"],
                    translations=definition["translations"],
                ),
                *self.constraints_properties(definition, with_doc=False),
            ]

    # enumerations

    def enumerations(self, definitions: list[Enumeration], place: Place) -> None:
        """
        The enumerations, one `str` enumeration each. The value of a member is the one of the
        XTF, so xsdata reads and writes it as it is.

        Args:
            definitions: The enumerations.
            place: Where the classes are defined.
        """
        for enumeration in definitions:
            members = "\n".join(
                f"{self.member_name(value)}: {' '.join(doc)}"
                for value, doc in enumeration.value_docs.items()
            ).strip()
            spec, _ = self.declare(
                enumeration.name,
                place,
                kind="enum",
                oid=enumeration.identifier,
                bases=["str", "Enum"],
                doc=self.member_docstring("\n".join(enumeration.doc), "Attributes", members),
            )
            spec.members = [
                MemberSpec(
                    self.member_name(value),
                    self.member_value(enumeration, value),
                    enumeration.value_translations.get(value, {}),
                    " ".join(enumeration.value_docs[value])
                    if value in enumeration.value_docs
                    else None,
                )
                for value in enumeration.values
            ]
            spec.properties = [
                PropertySpec(
                    "metadata",
                    {
                        "ili2py": {},
                        "interlis": {
                            "oid": enumeration.identifier,
                            "kind": "Enumeration",
                            "meta_attributes": self.meta_attributes(
                                enumeration.meta_attributes
                            ),
                            "translations": enumeration.translations,
                        },
                    },
                    annotation="dict",
                )
            ]

    @staticmethod
    def member_name(value: str) -> str:
        """The python name of a member, a sub value `a.b` becomes `A_B`."""
        return value.upper().replace(".", "_")

    # classes, structures and associations

    def classes(self, definitions: list[Class], place: Place, package_name: str) -> None:
        """
        The classes, structures and associations, see `class_spec`.

        Args:
            definitions: The classes.
            place: Where the classes are defined.
            package_name: The name of the package (model) they belong to.
        """
        for class_definition in definitions:
            self.class_spec(class_definition, place, package_name)

    def class_spec(self, definition: Class, place: Place, package_name: str) -> ClassSpec:
        """
        A class, structure or association. What an attribute brings along (its enumeration,
        line type or structure) is nested in the class body, as the template does it, so the
        fields find it by its short name. An embedded association is no object of its own,
        it hands over to `embedded_association_spec`.

        Args:
            definition: The class.
            place: Where the class is defined.
            package_name: The name of the package (model) it belongs to.

        Returns:
            The spec of the class.
        """
        if definition.embedded:
            return self.embedded_association_spec(definition, place, package_name)
        if definition.super_class:
            bases = [definition.super_class]
        elif definition.abstract:
            bases = ["ABC"]
        else:
            bases = []
        members = "\n".join(
            f"{attribute.name}: {' '.join(attribute.doc)}"
            for attribute in definition.attributes
            if attribute.doc
        ).strip()
        spec, body = self.declare(
            definition.name,
            place,
            oid=definition.identifier,
            bases=bases,
            meta=self.class_meta(definition, package_name),
            doc=self.member_docstring(" ".join(definition.doc), "Attributes", members),
        )
        self.nest_attribute_types(definition.attributes, body, package_name)
        spec.fields = self.object_fields(definition) + [
            self.attribute_field(attribute) for attribute in definition.attributes
        ]
        spec.properties = [
            self.metadata_property(
                oid=definition.identifier,
                kind=str(definition.kind),
                meta_attributes=self.meta_attributes(definition.meta_attributes),
                translations=definition.translations,
            ),
            *self.constraints_properties(definition),
            *self.geom_properties(definition),
        ]
        return spec

    def nest_attribute_types(
        self, attributes: list[Attribute], body: Place, package_name: str
    ) -> None:
        """
        What the attributes bring along, their enumeration, line type or structure, nested in
        the class body, so the fields find it by its short name.

        Args:
            attributes: The attributes of the class.
            body: The body of the class.
            package_name: The name of the package (model) it belongs to.
        """
        for attribute in attributes:
            if attribute.enumeration:
                self.enumerations([attribute.enumeration], body)
            if attribute.line_type:
                self.line_types([attribute.line_type], body)
            if attribute.type_related_type_class:
                self.classes([attribute.type_related_type_class], body, package_name)

    def embedded_association_spec(
        self, definition: Class, place: Place, package_name: str
    ) -> ClassSpec:
        """
        An association embedded in the classes it links, with attributes. The class stands
        for the element of the role: the reference and, in an element named by the
        association, its attributes (refman 2.3, 3.3.9; ili2c XSD generators). Those are
        nested in the class body as `Attributes`.

        Args:
            definition: The association.
            place: Where the class is defined.
            package_name: The name of the package (model) it belongs to.

        Returns:
            The spec of the class.
        """
        meta = self.class_meta(definition, package_name)
        spec, body = self.declare(
            definition.name,
            place,
            oid=definition.identifier,
            bases=["Ref"],
            meta={"namespace": self.ili_namespace},
            doc=self.docstring(definition.doc),
        )
        attributes, attributes_body = self.declare(
            "Attributes", body, meta={"namespace": meta["namespace"]}
        )
        self.nest_attribute_types(definition.attributes, attributes_body, package_name)
        attributes.fields = [
            self.attribute_field(attribute) for attribute in definition.attributes
        ]
        spec.fields = [
            FieldSpec.element(
                "attributes",
                # 2.4 names the element by the association, 2.3 by its qualified name
                meta.get("name", definition.name),
                "Attributes | None",
                meta["namespace"],
                interlis={
                    "oid": definition.identifier,
                    "translations": definition.translations,
                },
            )
        ]
        spec.properties = [
            self.metadata_property(
                oid=definition.identifier,
                kind=str(definition.kind),
                meta_attributes=self.meta_attributes(definition.meta_attributes),
                translations=definition.translations,
            )
        ]
        return spec

    def object_fields(self, definition: Class) -> list[FieldSpec]:
        """The TID and the further XML attributes of the objects of a class."""
        fields = []
        if definition.oid:
            fields.append(
                self.tid_field(
                    definition.oid.name,
                    f"{' | '.join(definition.oid.types)} | None",
                    {
                        "meta_attributes": {},
                        "type_restrictions": definition.oid.type_restrictions,
                        "translations": definition.oid.translations,
                    },
                )
            )
        elif definition.kind in ["Class", "View"] and not definition.inherits_oid:
            # an extending class keeps the TID field of the class defining the OID, the
            # objects of a view always have a TID
            fields.append(
                self.tid_field(
                    None,
                    "str | None",
                    {"meta_attributes": {}, "type_restrictions": None, "translations": {}},
                )
            )
        return fields + self.transfer_attributes(definition)

    def attribute_field(self, attribute: Attribute) -> FieldSpec:
        """
        The field of an attribute. Its `geometric` metadata tells the compact geometry
        reading which fields to pick up, without it the geometry stays as dataclasses. A
        structure with extensions is looked up late (`FieldSpec.late`).

        Args:
            attribute: The attribute.

        Returns:
            The field.
        """
        types = " | ".join(self.attribute_types(attribute))
        xml_type, namespace, tag = self.value_xml(attribute)
        choices = [self.choice(item) for item in attribute.structures]
        interlis: dict[str, Any] = {
            "oid": attribute.identifier,
            "meta_attributes": self.meta_attributes(attribute.meta_attributes),
            "type_restrictions": attribute.type_restrictions,
            "translations": attribute.translations,
        }
        if attribute.reference_targets:
            interlis["reference_targets"] = attribute.reference_targets
        return FieldSpec(
            self.field_name(attribute),
            f"list[{types}]" if attribute.is_list_type else f"{types} | None",
            xml_type,
            tag,
            namespace,
            multiple=attribute.is_list_type,
            choices=choices,
            late=bool(choices),
            interlis=interlis,
            geometric={
                "is_geometric": attribute.geometric,
                "multi": attribute.geometric_multi,
                "point_like": attribute.geometric_is_point_like,
                "line_like": attribute.geometric_is_line_like,
                "polygon_like": attribute.geometric_is_polygon_like,
                "arcs": attribute.geometric_arcs,
            },
        )
