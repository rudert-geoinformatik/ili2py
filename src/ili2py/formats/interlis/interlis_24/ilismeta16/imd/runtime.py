"""
The runtime classes of the IMD of a metamodel version, built from the core once per process
and shared by the reader and the writer: the specs of `spec_builder` become classes of
`readers.xtf.runtime.RuntimeClasses`. Beside the classes it knows what reading and writing
need of each core class: its runtime class, the enumerations of its fields and how the link
objects of an ORDERED role are grouped.

The cache is per process, as the xsdata converter registry, it is not thread safe at the first
build of a version.

Usage:
    runtime = ImdRuntime.of(MetamodelVersion.V2024_01_10_CEIS)
    transfer = runtime.classes.read("Model.imd")
"""

from enum import Enum
from typing import Any, ClassVar, get_type_hints

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.encoding import ImdEncoding, NamedField
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.spec_builder import CoreSpecBuilder
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    CoreObject,
    IlisMeta16Field,
    MetamodelVersion,
    Topic,
)
from ili2py.readers.xtf.runtime import RuntimeClasses

# a field with the core enumeration of its values, None if they are of another type
EnumeratedField = tuple[str, IlisMeta16Field, type[Enum] | None]


class ImdRuntime:
    """
    The runtime classes of the IMD of a metamodel version, see the module docstring.

    Attributes:
        builder: The spec builder the classes are built of.
        classes: The runtime classes, built.
        core_classes: The core class of each runtime class of a class, structure or link.
        topics: The topic of each runtime class of a basket.
    """

    _runtimes: ClassVar[dict[MetamodelVersion, "ImdRuntime"]] = {}

    def __init__(self, builder: CoreSpecBuilder):
        """
        Args:
            builder: The spec builder of the metamodel version.
        """
        self.builder = builder
        self.classes = RuntimeClasses(builder.name, builder.build(), builder.transfer).build()
        self.core_classes = {
            self.classes.classes[key]: core_class
            for core_class in self.encoding.core_classes.values()
            if (key := builder.class_key(core_class)) in self.classes.classes
        }
        self.topics = {
            self.classes.classes[key]: topic
            for topic in Topic
            if (key := self.basket_key(topic)) in self.classes.classes
        }
        encoding = self.encoding
        self._stored = {
            core_class: self.enumerated(
                core_class,
                [
                    (field.name, field.description)
                    for field in encoding.transfer_fields(core_class)
                    if not field.embedded
                ],
            )
            for core_class in encoding.core_classes.values()
        }
        self._link_attributes = {
            core_class: self.enumerated(core_class, encoding.attributes(core_class))
            for core_class in encoding.core_classes.values()
        }

    @classmethod
    def of(cls, version: MetamodelVersion) -> "ImdRuntime":
        """The runtime of a metamodel version, built at its first use."""
        if version not in cls._runtimes:
            builder = CoreSpecBuilder.of(version)(f"imd_{version.name.lower()}")
            cls._runtimes[version] = cls(builder)
        return cls._runtimes[version]

    @property
    def version(self) -> MetamodelVersion:
        """The metamodel version."""
        return self.builder.version

    @property
    def encoding(self) -> ImdEncoding:
        """How the IMD of the version encodes the core classes."""
        return self.builder.encoding

    # the runtime classes

    def runtime_class(self, key: str) -> type:
        """The runtime class of a key."""
        return self.classes.classes[key]

    def runtime_class_of(self, core_class: type[CoreObject]) -> type:
        """The runtime class of a core class, of an embedded association its link element."""
        return self.runtime_class(self.builder.class_key(core_class))

    def basket_key(self, topic: Topic) -> str:
        """The key of the runtime class of the basket of a topic."""
        return f"{self.builder.topic_key(topic)}.{topic}TOPIC"

    def envelope_class(self, name: str) -> type:
        """A runtime class of the transfer envelope (`HeaderSection`, `Model`, ...)."""
        return self.runtime_class(f"{self.builder.name}.xtf_opening.{name}")

    def enumeration_class(self, owner: type[CoreObject], enumeration: type[Enum]) -> type:
        """
        The runtime enumeration of a field of a core class, it holds the values of the
        version only.

        Args:
            owner: The core class with the field.
            enumeration: The core enumeration of the field.

        Returns:
            The runtime enumeration.
        """
        return self.runtime_class(f"{self.builder.class_key(owner)}.{enumeration.__name__}")

    def structure_class(self, owner: type[CoreObject], name: str) -> type:
        """
        The runtime class of the element of a structure attribute of a core class, the
        wrapper holding the structure elements.

        Args:
            owner: The core class with the attribute.
            name: The python name of the attribute.

        Returns:
            The runtime class of the wrapper.
        """
        return self.runtime_class(f"{self.builder.class_key(owner)}.{name}Struct")

    def reference_class(self, association: type[CoreObject] | None = None) -> type:
        """The runtime class of a reference, of an embedded role with link its own one."""
        if association is not None and self.encoding.has_link(association):
            return self.runtime_class(self.builder.link_reference(association))
        return self.runtime_class(self.builder.reference)

    # what reading and writing need of a core class

    @classmethod
    def enumerated(
        cls, core_class: type[CoreObject], fields: list[NamedField]
    ) -> list[EnumeratedField]:
        """
        The fields of a core class with the core enumeration of each one, if any. Reader and
        writer need it for every element, so it is looked up once per class.

        Args:
            core_class: The core class.
            fields: The fields with their IlisMeta16 metadata.

        Returns:
            The fields with their core enumeration, None for a field of another type.
        """
        hints = get_type_hints(core_class)
        return [
            (name, description, cls.enumeration_of(hints[name]))
            for name, description in fields
        ]

    def stored_fields(self, core_class: type[CoreObject]) -> list[EnumeratedField]:
        """The fields stored in the element of a core class, not the roles embedded in it."""
        return self._stored[core_class]

    def link_attributes(self, association: type[CoreObject]) -> list[EnumeratedField]:
        """The attributes of an association, written in its role if it is embedded."""
        return self._link_attributes[association]

    @staticmethod
    def enumeration_of(hint: Any) -> type[Enum] | None:
        """The enumeration of a field, None if its values are of another type."""
        value_type = CoreSpecBuilder.value_type(hint)
        return (
            value_type
            if isinstance(value_type, type) and issubclass(value_type, Enum)
            else None
        )

    def has_ordered_role(self, core_class: type[CoreObject]) -> bool:
        """If the class is an association with an ORDERED role."""
        return any(description.ordered for _, description in self.encoding.roles(core_class))

    def ordered_by(self, link: CoreObject) -> tuple:
        """
        The link objects of an ORDERED role are ordered within this group: the association
        and the objects of its roles which are not ORDERED.
        """
        return (type(link),) + tuple(
            getattr(link, name)
            for name, description in self.encoding.roles(type(link))
            if not description.ordered
        )
