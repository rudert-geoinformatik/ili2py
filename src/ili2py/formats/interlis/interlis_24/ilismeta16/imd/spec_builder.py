"""
Builds the class specs (`readers.xtf.specs`) to read and write an IMD from the core classes,
for one metamodel version. An IMD is an XTF 2.4 transfer of IlisMeta16, so the specs become
runtime classes as the ones of any model do (`readers.xtf.runtime.RuntimeClasses`), only their
source is the core instead of an IMD.

Which elements a class has in the transfer and in which order tells the encoding
(`encoding.ImdEncoding`), the metadata of a field (`metamodel.IlisMeta16Field`) tells what it
is, the python type of the field the type of its value:

- an attribute is an element with the value as text, an enumeration becomes an enumeration
- a structure attribute is an element holding the structure elements, each one named by its
  concrete structure (refman 2.4, 3.3.11)
- a reference and a role are an element with `ili:ref` and `ili:order_pos`, an embedded role
  of an association with attributes holds them in an element named by the association
  (refman 2.4, 4.3.9.1)

One builder per metamodel version, chosen by `CoreSpecBuilder.of` as
`RuntimeLibrary.spec_builder` chooses one per INTERLIS version.
"""

import types
from enum import Enum
from typing import Any, ClassVar, Union, get_args, get_origin, get_type_hints

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.encoding import (
    ImdEncoding,
    TransferField,
)
from ili2py.interfaces.interlis import interlis_24
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    CoreObject,
    FieldKind,
    IlisMeta16Field,
    MetamodelVersion,
    Topic,
)
from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec, MemberSpec


class CoreSpecBuilder:
    """
    Builds the specs of the IMD of a metamodel version, the subclasses name the version.

    Usage:
        builder = CoreSpecBuilder.of(MetamodelVersion.V2022_10_10)("imd")
        with RuntimeClasses(builder.name, builder.build(), builder.transfer) as classes:
            transfer = classes.read("Model.imd")

    Attributes:
        name: The name of the classes, the first part of every key.
        specs: The specs built so far, key is the key of the class.
        encoding: How the IMD of the version encodes the core classes.
        version: The metamodel version the subclass builds for.
        model_name: The name of the metamodel, its namespace and the first part of the keys of
            the core classes.
    """

    version: ClassVar[MetamodelVersion]
    model_name: ClassVar[str] = "IlisMeta16"

    def __init__(self, name: str):
        """
        Args:
            name: The name of the classes, the first part of every key.
        """
        self.name = name
        self.specs: dict[str, ClassSpec] = {}
        self.encoding = ImdEncoding(self.version)

    @classmethod
    def builds(cls, version: MetamodelVersion) -> bool:
        """If the subclass builds the specs of the metamodel version."""
        return version == cls.version

    @staticmethod
    def of(version: MetamodelVersion) -> type["CoreSpecBuilder"]:
        """
        The builder of a metamodel version.

        Args:
            version: The metamodel version.

        Returns:
            The builder class.

        Raises:
            ValueError: If no builder builds the version.
        """
        for builder_class in CoreSpecBuilder.__subclasses__():
            if builder_class.builds(version):
                return builder_class
        raise ValueError(f"metamodel version '{version}' not supported")

    @property
    def namespace(self) -> str:
        """The namespace of the elements of IlisMeta16."""
        return f"{interlis_24.base_url}/{self.model_name}"

    @property
    def ili_namespace(self) -> str:
        """The namespace of the transfer elements and of tid, ref, bid."""
        return interlis_24.namespace_map["ili"]

    @property
    def transfer(self) -> str:
        """The key of the class of the root element of the IMD."""
        return f"{self.name}.xtf_opening.Transfer"

    @property
    def reference(self) -> str:
        """The key of the class of a reference or role, `ili:ref` and `ili:order_pos`."""
        return f"{self.name}.references.Ref"

    def build(self) -> list[ClassSpec]:
        """
        Builds the specs of the references, of the core classes of the version as the IMD
        encodes them, of the baskets of the topics and of the transfer.

        Returns:
            The specs.
        """
        self.references()
        for core_class in self.encoding.core_classes.values():
            if not self.encoding.is_embedded(core_class):
                self.core_class(core_class)
        for association in self.encoding.embedded_links():
            self.link(association)
        baskets = {topic: basket for topic in Topic if (basket := self.basket(topic))}
        self.xtf_opening(baskets)
        return list(self.specs.values())

    def declare(self, key: str, **kwargs: Any) -> ClassSpec:
        """
        Creates the spec of a class.

        Args:
            key: The key of the class.
            kwargs: Further attributes of the spec.

        Returns:
            The spec.
        """
        spec = ClassSpec(key=key, name=key.rsplit(".", 1)[-1], **kwargs)
        self.specs[key] = spec
        return spec

    def topic_key(self, topic: Topic) -> str:
        """The key of a topic, the core classes of the topic are below it."""
        return f"{self.name}.{self.model_name}.{topic}"

    def class_key(self, core_class: type[CoreObject]) -> str:
        """The key of the runtime class of a core class."""
        description = self.encoding.description(core_class)
        return f"{self.topic_key(description.topic)}.{description.name}"

    def concrete(self, core_class: type[CoreObject]) -> list[type[CoreObject]]:
        """The classes of objects a value of the core class can be: its concrete extensions."""
        return [
            extension
            for extension in core_class.extensions(self.version)
            if not self.encoding.description(extension).abstract
        ]

    def choice(self, core_class: type[CoreObject]) -> ChoiceSpec:
        """The element of an object of a core class, named by the class."""
        return ChoiceSpec(
            self.encoding.description(core_class).name,
            "{" + self.class_key(core_class) + "}",
            self.namespace,
        )

    # the references

    def references(self) -> None:
        """The class of a reference or role: the tid referenced, the position if ORDERED."""
        spec = self.declare(self.reference, meta={"namespace": self.ili_namespace})
        spec.fields = [
            FieldSpec.attribute("ref", None, self.ili_namespace),
            FieldSpec.attribute("order_pos", None, self.ili_namespace, "int | None"),
        ]

    def link_reference(self, association: type[CoreObject]) -> str:
        """The key of the class of an embedded role holding the attributes of its link."""
        return f"{self.name}.references.{self.encoding.description(association).name}Ref"

    def link(self, association: type[CoreObject]) -> None:
        """
        The element of the attributes of an embedded association and the reference holding it
        (refman 2.4, 4.3.9.1).

        Args:
            association: The core class of the association.
        """
        key = self.class_key(association)
        spec = self.declare(key, meta={"namespace": self.namespace})
        spec.fields = [
            self.field(key, element)
            for element in self.encoding.own_transfer_fields(association)
        ]
        reference = self.declare(
            self.link_reference(association),
            bases=["{" + self.reference + "}"],
            meta={"namespace": self.ili_namespace},
        )
        reference.fields = [
            FieldSpec.element(
                "link",
                self.encoding.description(association).name,
                "{" + key + "} | None",
                self.namespace,
            )
        ]

    # the core classes

    def core_class(self, core_class: type[CoreObject]) -> None:
        """
        The spec of a core class with the elements of the transfer it adds to its base: the
        tid if it is the first class with one, then the elements in the order of the
        transfer.

        Args:
            core_class: The core class.
        """
        key = self.class_key(core_class)
        base = core_class.ilismeta16_base()
        spec = self.declare(
            key,
            bases=["{" + self.class_key(base) + "}"] if base else [],
            meta={"namespace": self.namespace},
        )
        if self.encoding.has_tid(core_class) and not (base and self.encoding.has_tid(base)):
            spec.fields.append(
                FieldSpec.attribute("tid", "tid", self.ili_namespace, "str | None")
            )
        spec.fields += [
            self.field(key, element)
            for element in self.encoding.own_transfer_fields(core_class)
        ]

    def field(self, owner_key: str, element: TransferField) -> FieldSpec:
        """
        The spec of an element of the transfer, see the module docstring.

        Args:
            owner_key: The key of the class of the element, the classes of its values are
                nested there.
            element: The element.

        Returns:
            The spec, always optional: what is MANDATORY is checked on the core objects.
        """
        description = element.description
        tag = description.name_in(self.version, element.name)
        if description.kind in (FieldKind.REFERENCE, FieldKind.ROLE):
            annotation = "{" + self.reference_of(element) + "}"
        else:
            value_type = self.value_type(get_type_hints(element.owner)[element.name])
            if description.kind == FieldKind.STRUCTURE:
                annotation = self.structure(
                    f"{owner_key}.{element.name}Struct", value_type, description
                )
            else:
                annotation = self.simple_type(owner_key, value_type, description)
        return FieldSpec.element(element.name, tag, f"{annotation} | None", self.namespace)

    def reference_of(self, element: TransferField) -> str:
        """The key of the class of a reference, an embedded link has its own."""
        if element.embedded and self.encoding.has_link(element.owner):
            return self.link_reference(element.owner)
        return self.reference

    @staticmethod
    def value_type(hint: Any) -> Any:
        """The type of a value of a field, without None and without the list of BAG / LIST."""
        if get_origin(hint) in (Union, types.UnionType):
            hint = next(arg for arg in get_args(hint) if arg is not type(None))
        if get_origin(hint) is list:
            hint = get_args(hint)[0]
        return hint

    def simple_type(
        self, owner_key: str, value_type: type, description: IlisMeta16Field
    ) -> str:
        """
        The annotation of a value of a simple type, an enumeration is a class of its own with
        the values of the version.

        Args:
            owner_key: The key of the spec of the class with the field.
            value_type: The python type of the value.
            description: The IlisMeta16 metadata of the field, it tells the values of the
                version.

        Returns:
            The annotation.
        """
        if not issubclass(value_type, Enum):
            return value_type.__name__
        key = f"{owner_key}.{value_type.__name__}"
        if key not in self.specs:
            self.declare(
                key,
                kind="enum",
                bases=["str", "Enum"],
                members=[
                    MemberSpec(member.name, member.value, {})
                    for member in value_type
                    if description.has_value(self.version, member.value)
                ],
            )
        return "{" + key + "}"

    def structure(
        self, key: str, structure_class: type[CoreObject], description: IlisMeta16Field
    ) -> str:
        """
        The element of a structure attribute, it holds the structure elements, each one
        named by its concrete structure.

        Args:
            key: The key of the class of the element.
            structure_class: The structure declared.
            description: The IlisMeta16 metadata of the field.

        Returns:
            The annotation of the element.
        """
        choices = [self.choice(extension) for extension in self.concrete(structure_class)]
        union = ChoiceSpec.union(choices)
        multiple = description.collection is not None
        spec = self.declare(key, meta={"namespace": self.namespace})
        spec.fields = [
            FieldSpec(
                "struct_content",
                f"list[{union}]" if multiple else f"{union} | None",
                "Elements",
                multiple=multiple,
                choices=choices,
            )
        ]
        return "{" + key + "}"

    # the transfer

    def basket(self, topic: Topic) -> str | None:
        """
        The basket of a topic, it holds the objects of the classes and link objects of the
        topic.

        Args:
            topic: The topic.

        Returns:
            The key of the basket, None if the version has no objects in the topic.
        """
        core_classes = [
            core_class
            for core_class in self.encoding.core_classes.values()
            if self.encoding.description(core_class).topic == topic
            and self.encoding.in_basket(core_class)
        ]
        if not core_classes:
            return None
        spec = self.declare(f"{self.topic_key(topic)}.{topic}TOPIC", meta={"name": topic})
        choices = [self.choice(core_class) for core_class in core_classes]
        spec.fields = [
            FieldSpec.elements("elements", f"list[{ChoiceSpec.union(choices)}]", choices),
            *[FieldSpec.attribute(name, None, self.ili_namespace) for name in ["bid", "kind"]],
        ]
        return spec.key

    def xtf_opening(self, baskets: dict[Topic, str]) -> None:
        """
        The transfer with its header and data section, the entry point of reading.

        Args:
            baskets: The key of the basket of each topic with objects.
        """
        namespace = self.ili_namespace
        data_section = self.declare(
            f"{self.name}.xtf_opening.DataSection", meta={"namespace": namespace}
        )
        choices = [
            ChoiceSpec(topic, "{" + basket + "}", self.namespace)
            for topic, basket in baskets.items()
        ]
        data_section.fields = [
            FieldSpec.elements("baskets", f"list[{ChoiceSpec.union(choices)}]", choices)
        ]
        model = self.declare(f"{self.name}.xtf_opening.Model", meta={"namespace": namespace})
        model.fields = [FieldSpec("name", "str | None", "Text")]
        models = self.declare(f"{self.name}.xtf_opening.ModelsType")
        models.fields = [
            FieldSpec.elements(
                "choice",
                "list[{" + model.key + "}]",
                [ChoiceSpec("model", "{" + model.key + "}", namespace)],
            )
        ]
        header = self.declare(
            f"{self.name}.xtf_opening.HeaderSection", meta={"namespace": namespace}
        )
        header.fields = [
            FieldSpec.element(
                "models", "models", "{" + models.key + "}", namespace, required=True
            ),
            *[
                FieldSpec.element(name, None, "str | None", namespace)
                for name in ["sender", "version", "comment"]
            ],
        ]
        transfer = self.declare(
            self.transfer, meta={"namespace": namespace, "name": "transfer"}
        )
        transfer.fields = [
            FieldSpec.element(name, None, "{" + section.key + "}", namespace, required=True)
            for name, section in [("headersection", header), ("datasection", data_section)]
        ]


class V2022_10_10SpecBuilder(CoreSpecBuilder):
    """The IMD of the published IlisMeta16 `2022-10-10`."""

    version = MetamodelVersion.V2022_10_10


class V2024_01_10CeisSpecBuilder(CoreSpecBuilder):
    """The IMD of ili2c's IlisMeta16 `2024-01-10ceis`, with its additions."""

    version = MetamodelVersion.V2024_01_10_CEIS
