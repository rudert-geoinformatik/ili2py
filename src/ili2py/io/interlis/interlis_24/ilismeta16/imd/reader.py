"""
Reads an IMD (ili2c `-oIMD16`) into core objects. The IMD is read with the runtime classes
built from the core (`spec_builder`), once per metamodel version, then each runtime object
becomes the core object of its class: the tid its OID, a reference an `ElementRef`, an embedded
role a link object of its association (refman 2.4, 4.3.9.1), the order of the link objects of
an ORDERED role the one of their `order_pos`.

Before the content the header is checked: an XTF 2.4 transfer of IlisMeta16, written by ili2c
5.6.9 or newer (D7, other senders are accepted). The metamodel version is not in the IMD
(the header names the model only): ili2c writes its own compile of IlisMeta16
(`2024-01-10ceis`), the IMD of another sender is read as the published one (`2022-10-10`) if
it holds nothing of ili2c's additions.

Usage:
    imd = ImdReader().read("Model.imd")
    models = [element for element in imd.objects() if isinstance(element, Model)]
"""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field, fields
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar, get_type_hints

from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.parsers.config import ParserConfig

from ili2py.interfaces.interlis import interlis_24
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    FieldKind,
    IdentifiedObject,
    IlisMeta16Field,
    MetamodelVersion,
    Topic,
)
from ili2py.io.interlis.interlis_24.ilismeta16.imd.encoding import TransferField
from ili2py.io.interlis.interlis_24.ilismeta16.imd.spec_builder import CoreSpecBuilder
from ili2py.readers.xtf.runtime import RuntimeClasses
from ili2py.readers.xtf.xsdata_backend import XsdataBackend


class UnsupportedImdError(ValueError):
    """The IMD is none ili2py reads: no XTF 2.4 of IlisMeta16, old ili2c, unknown content."""


@dataclass(frozen=True)
class Sender:
    """
    The tool which wrote the IMD, as the header names it (`ili2c-5.6.9-<commit>`,
    `ili2c-5.6.10-SNAPSHOT-<commit>`).

    Attributes:
        tool: The name of the tool, the whole sender if it does not follow the pattern.
        version: The version numbers, empty if unknown.
        snapshot: If it is a SNAPSHOT, it is older than the release of its version.
        value: The sender as the header names it, None if it names none.
    """

    PATTERN: ClassVar[re.Pattern] = re.compile(
        r"^(?P<tool>[^-]+)-(?P<version>\d+(?:\.\d+)*)(?P<snapshot>-SNAPSHOT)?(?:-.*)?$"
    )
    ILI2C: ClassVar[str] = "ili2c"
    # D7: IMDs of older ili2c versions are wrong, they have to be compiled again
    MINIMUM_ILI2C: ClassVar[tuple[int, ...]] = (5, 6, 9)

    tool: str
    version: tuple[int, ...] = ()
    snapshot: bool = False
    value: str | None = None

    @classmethod
    def parse(cls, sender: str | None) -> "Sender":
        """The sender of a header value, an unknown one keeps the value as tool."""
        match = cls.PATTERN.match(sender or "")
        if match is None:
            return cls(sender or "", value=sender)
        version = tuple(int(number) for number in match["version"].split("."))
        return cls(match["tool"], version, bool(match["snapshot"]), sender)

    @property
    def is_ili2c(self) -> bool:
        """If ili2c wrote the IMD."""
        return self.tool == self.ILI2C

    @property
    def is_supported(self) -> bool:
        """If supported: ili2c from 5.6.9 on (not a SNAPSHOT of 5.6.9), any other sender."""
        if not self.is_ili2c:
            return True
        release = (self.version, not self.snapshot)
        return release >= (self.MINIMUM_ILI2C, True)


@dataclass(frozen=True)
class ImdHeader:
    """
    What the header of the IMD tells, read before the content.

    Attributes:
        models: The models of the transfer.
        sender: The tool which wrote the IMD.
    """

    models: list[str]
    sender: Sender

    @classmethod
    def read(cls, path: str | Path) -> "ImdHeader":
        """
        Reads the header section, the data section is not touched.

        Args:
            path: The path of the IMD.

        Returns:
            The header.

        Raises:
            UnsupportedImdError: If the IMD is no XTF 2.4 transfer of IlisMeta16.
        """
        ili = interlis_24.namespace_map["ili"]
        models: list[str] = []
        sender = None
        for _, element in ET.iterparse(path, events=("end",)):
            if element.tag == f"{{{ili}}}model":
                models.append(element.text or "")
            elif element.tag == f"{{{ili}}}sender":
                sender = element.text
            elif element.tag == f"{{{ili}}}headersection":
                break
        else:
            raise UnsupportedImdError(f"{path}: no header section of an XTF 2.4 transfer")
        if CoreSpecBuilder.model_name not in models:
            raise UnsupportedImdError(
                f"{path}: no transfer of {CoreSpecBuilder.model_name}, models {models}"
            )
        return cls(models, Sender.parse(sender))


@dataclass
class ImdBasket:
    """
    A basket of the IMD with its core objects.

    Attributes:
        bid: The basket id, ili2c writes `MODEL.<model>`.
        topic: The topic of IlisMeta16 the basket holds.
        objects: The objects and link objects in the order of the IMD, the link objects of
            an embedded role after the object holding it. Link objects of an ORDERED role
            are in the order of the role (`CoreObjectBuilder.order`).
    """

    bid: str
    topic: Topic
    objects: list[CoreObject] = field(default_factory=list)


@dataclass
class Imd:
    """
    An IMD read into core objects.

    Attributes:
        version: The metamodel version the IMD was read as.
        header: The header of the IMD.
        baskets: The baskets in the order of the IMD.
    """

    version: MetamodelVersion
    header: ImdHeader
    baskets: list[ImdBasket]

    def objects(self) -> Iterator[CoreObject]:
        """The objects of all baskets."""
        for basket in self.baskets:
            yield from basket.objects


# a field read from an element: python name, IlisMeta16 metadata, core enumeration (or None)
StoredField = tuple[str, IlisMeta16Field, type[Enum] | None]


class CoreObjectBuilder:
    """
    Turns the runtime objects of an IMD of one metamodel version into core objects, see the
    module docstring.

    Attributes:
        builder: The spec builder the runtime classes are built of, it knows the encoding.
        classes: The runtime classes.
        core_classes: The core class of each runtime class of a class, structure or link.
        topics: The topic of each runtime class of a basket.
        stored: The fields of each core class read from its element, the roles of a link
            object included, the embedded ones not, each with its core enumeration (if any).
        embedded: The roles embedded in the element of each core class.
        roles: The roles of each association.
        link_attributes: The attributes of each association, as `stored`.
        transfer_fields: The elements of the transfer of each core class.
        attributed_links: The embedded associations with attributes, written in their role.
        in_basket: The core classes with objects of their own in a basket.
        written_roles: The role written of each embedded association.
        foreign_fields: The fields of each core class which are not in the metamodel version.
    """

    def __init__(self, builder: CoreSpecBuilder, classes: RuntimeClasses):
        """
        Args:
            builder: The spec builder the runtime classes are built of.
            classes: The runtime classes, built.
        """
        self.builder = builder
        self.classes = classes
        self.core_classes = {
            classes.classes[key]: core_class
            for core_class in builder.encoding.core_classes.values()
            if (key := builder.class_key(core_class)) in classes.classes
        }
        self.topics = {
            classes.classes[key]: topic
            for topic in Topic
            if (key := f"{builder.topic_key(topic)}.{topic}TOPIC") in classes.classes
        }
        encoding = builder.encoding
        self.stored: dict[type[CoreObject], list[StoredField]] = {}
        self.embedded: dict[type[CoreObject], list[TransferField]] = {}
        self.roles: dict[type[CoreObject], list[tuple[str, IlisMeta16Field]]] = {}
        self.link_attributes: dict[type[CoreObject], list[StoredField]] = {}
        self.transfer_fields: dict[type[CoreObject], list[TransferField]] = {}
        self.attributed_links = set(encoding.embedded_links())
        self.in_basket = {
            core_class
            for core_class in encoding.core_classes.values()
            if encoding.in_basket(core_class)
        }
        self.foreign_fields = {
            core_class: [
                dataclass_field.name
                for dataclass_field in fields(core_class)  # type: ignore[arg-type]
                if (description := IlisMeta16Field.of(dataclass_field)) is not None
                and builder.version not in description.versions
            ]
            for core_class in encoding.core_classes.values()
        }
        self.written_roles = {
            core_class: embedding[0][1].name
            for core_class in encoding.core_classes.values()
            if (embedding := encoding.embedding(core_class))
        }
        for core_class in encoding.core_classes.values():
            transfer_fields = encoding.transfer_fields(core_class)
            self.transfer_fields[core_class] = transfer_fields
            self.stored[core_class] = self.with_enumerations(
                core_class,
                [
                    (field.name, field.description)
                    for field in transfer_fields
                    if not field.embedded
                ],
            )
            self.embedded[core_class] = [field for field in transfer_fields if field.embedded]
            self.roles[core_class] = encoding.roles(core_class)
            self.link_attributes[core_class] = self.with_enumerations(
                core_class, encoding.attributes(core_class)
            )

    @staticmethod
    def with_enumerations(
        core_class: type[CoreObject], fields: list[tuple[str, IlisMeta16Field]]
    ) -> list[StoredField]:
        """The fields with the core enumeration of each one, None if it has none."""
        hints = get_type_hints(core_class)
        return [
            (name, description, CoreObjectBuilder.enumeration_of(hints[name]))
            for name, description in fields
        ]

    @staticmethod
    def enumeration_of(hint: Any) -> type[Enum] | None:
        """The enumeration of a field, None if its values are of another type."""
        value_type = CoreSpecBuilder.value_type(hint)
        return (
            value_type
            if isinstance(value_type, type) and issubclass(value_type, Enum)
            else None
        )

    @property
    def version(self) -> MetamodelVersion:
        """The metamodel version."""
        return self.builder.version

    def baskets(self, transfer: Any) -> list[ImdBasket]:
        """
        The baskets of a transfer of the runtime classes with their core objects.

        Args:
            transfer: The transfer read with the runtime classes.

        Returns:
            The baskets in the order of the transfer.
        """
        baskets = []
        for runtime_basket in transfer.datasection.baskets:
            basket = ImdBasket(runtime_basket.bid, self.topics[type(runtime_basket)])
            positions: dict[int, int] = {}
            for element in runtime_basket.elements:
                core_object = self.core_object(element)
                if (position := self.position(element)) is not None:
                    positions[len(basket.objects)] = position
                basket.objects.append(core_object)
                for link, link_position in self.embedded_links(element, core_object):
                    if link_position is not None:
                        positions[len(basket.objects)] = link_position
                    basket.objects.append(link)
            self.order(basket.objects, positions)
            baskets.append(basket)
        return baskets

    def core_object(self, element: Any) -> CoreObject:
        """
        The core object of a runtime object of a class, structure or link object, without the
        roles embedded in it.

        Args:
            element: The runtime object.

        Returns:
            The core object.

        Raises:
            UnsupportedImdError: If the object is not a valid object of its core class.
        """
        core_class = self.core_classes[type(element)]
        values = self.values(self.stored[core_class], element)
        if issubclass(core_class, IdentifiedObject):
            values["oid"] = element.tid
        return self.create(core_class, values, getattr(element, "tid", None))

    def values(self, fields: list[StoredField], element: Any) -> dict[str, Any]:
        """The core values of the fields of a runtime object, without the empty ones."""
        return {
            name: value
            for name, description, enumeration in fields
            if (value := self.value(description, enumeration, getattr(element, name)))
            is not None
        }

    def value(
        self, description: IlisMeta16Field, enumeration: type[Enum] | None, value: Any
    ) -> Any:
        """
        The core value of a field, None if the field has no value.

        Args:
            description: The IlisMeta16 metadata of the field.
            enumeration: The core enumeration of the field, None if it has none.
            value: The runtime value.

        Returns:
            The core value.
        """
        if value is None:
            return None
        if description.kind in (FieldKind.REFERENCE, FieldKind.ROLE):
            return ElementRef(value.ref)
        if description.kind == FieldKind.STRUCTURE:
            content = value.struct_content
            if description.collection is not None:
                return [self.core_object(item) for item in content]
            return None if content is None else self.core_object(content)
        if enumeration is not None:
            return self.enumeration(enumeration, description, getattr(value, "value", value))
        return value

    def enumeration(
        self, enumeration: type[Enum], description: IlisMeta16Field, value: str
    ) -> Enum | None:
        """
        The core enumeration value of a field. A value which is none of the metamodel version
        fails on strict reading already (xsdata), on lenient reading it is skipped.

        Args:
            enumeration: The core enumeration of the field.
            description: The IlisMeta16 metadata of the field.
            value: The value as read.

        Returns:
            The core value, None if it is none of the version.
        """
        if value not in enumeration._value2member_map_ or not description.has_value(
            self.version, value
        ):
            return None
        return enumeration(value)

    def embedded_links(
        self, element: Any, carrier: CoreObject
    ) -> Iterator[tuple[CoreObject, int | None]]:
        """
        The link objects of the roles embedded in a runtime object, with their `order_pos`.

        Args:
            element: The runtime object holding the roles.
            carrier: Its core object, the object of the other role.

        Yields:
            Each link object with its `order_pos`, None without one.
        """
        for embedded in self.embedded[self.core_classes[type(element)]]:
            reference = getattr(element, embedded.name)
            if reference is None:
                continue
            yield self.link(embedded, reference, carrier), reference.order_pos

    def link(self, embedded: TransferField, reference: Any, carrier: CoreObject) -> CoreObject:
        """
        The link object of an embedded role: the role written is the reference, the other
        role is the object holding it, the attributes are in the reference (refman 2.4,
        4.3.9.1).

        Args:
            embedded: The embedded role.
            reference: The runtime reference of the role.
            carrier: The core object holding the role.

        Returns:
            The link object.
        """
        association = embedded.owner
        values: dict[str, Any] = {
            name: ElementRef(reference.ref)
            if name == embedded.name
            else ElementRef(carrier.oid)  # type: ignore[attr-defined]
            for name, _ in self.roles[association]
        }
        link = getattr(reference, "link", None)
        if link is not None:
            values.update(self.values(self.link_attributes[association], link))
        return self.create(association, values, None)

    def position(self, element: Any) -> int | None:
        """The `order_pos` of a link object, None for any other object or without one."""
        core_class = self.core_classes[type(element)]
        if self.builder.encoding.description(core_class).kind != ClassKind.ASSOCIATION:
            return None
        return next(
            (
                reference.order_pos
                for name, _ in self.roles[core_class]
                if (reference := getattr(element, name)) is not None
                and reference.order_pos is not None
            ),
            None,
        )

    def order(self, objects: list[CoreObject], positions: dict[int, int]) -> None:
        """
        Puts the link objects of an ORDERED role in the order of their `order_pos`: the order
        of the link objects of one object is the order of the role. Only the places of these
        link objects are used, an IMD in that order already stays as it is.

        Args:
            objects: The objects of the basket, ordered in place.
            positions: The `order_pos` of the link objects having one, key is the index.
        """
        groups: dict[tuple, list[int]] = {}
        for index in positions:
            groups.setdefault(self.ordered_by(objects[index]), []).append(index)
        for indices in groups.values():
            in_order = [objects[index] for index in sorted(indices, key=positions.__getitem__)]
            for index, link in zip(indices, in_order, strict=True):
                objects[index] = link

    def ordered_by(self, link: CoreObject) -> tuple:
        """The association and the objects of its roles which are not ORDERED."""
        return (type(link),) + tuple(
            getattr(link, name)
            for name, description in self.roles[type(link)]
            if not description.ordered
        )

    @staticmethod
    def create(core_class: type[CoreObject], values: dict[str, Any], tid: str | None) -> Any:
        """
        Creates a core object.

        Raises:
            UnsupportedImdError: If a MANDATORY value is missing.
        """
        try:
            return core_class(**values)
        except TypeError as error:
            raise UnsupportedImdError(f"{core_class.__name__} {tid or ''}: {error}") from error


class ImdReader:
    """
    Reads IMDs into core objects, see the module docstring. The runtime classes of a
    metamodel version are built once and shared by all readers.

    Usage:
        imd = ImdReader(strict=False, check_sender=False).read("old.imd")

    Attributes:
        strict: If the IMD is read strictly: an element, attribute or value the metamodel
            version does not know fails. Otherwise they are skipped.
        check_sender: If IMDs of ili2c older than 5.6.9 are rejected (D7).
    """

    _builders: ClassVar[dict[MetamodelVersion, CoreObjectBuilder]] = {}

    STRICT: ClassVar[ParserConfig] = ParserConfig(
        fail_on_unknown_properties=True,
        fail_on_unknown_attributes=True,
        fail_on_converter_warnings=True,
    )
    LENIENT: ClassVar[ParserConfig] = ParserConfig(fail_on_unknown_properties=False)

    def __init__(self, strict: bool = True, check_sender: bool = True):
        """
        Args:
            strict: If the IMD is read strictly.
            check_sender: If IMDs of ili2c older than 5.6.9 are rejected.
        """
        self.strict = strict
        self.check_sender = check_sender

    @classmethod
    def builder(cls, version: MetamodelVersion) -> CoreObjectBuilder:
        """The builder of the core objects of a metamodel version, built at the first use."""
        if version not in cls._builders:
            spec_builder = CoreSpecBuilder.of(version)(f"imd_{version.name.lower()}")
            classes = RuntimeClasses(
                spec_builder.name, spec_builder.build(), spec_builder.transfer
            ).build()
            cls._builders[version] = CoreObjectBuilder(spec_builder, classes)
        return cls._builders[version]

    @staticmethod
    def candidates(sender: Sender) -> list[MetamodelVersion]:
        """
        The metamodel versions an IMD can be, tried in this order: ili2c writes its own
        compile, another sender the published model or ili2c's.
        """
        if sender.is_ili2c:
            return [MetamodelVersion.V2024_01_10_CEIS]
        return [MetamodelVersion.V2022_10_10, MetamodelVersion.V2024_01_10_CEIS]

    def read(self, path: str | Path) -> Imd:
        """
        Reads an IMD.

        Args:
            path: The path of the IMD.

        Returns:
            The IMD with its core objects.

        Raises:
            UnsupportedImdError: If the IMD is no XTF 2.4 of IlisMeta16, of an ili2c older
                than 5.6.9 (with `check_sender`) or of no known metamodel version.
        """
        header = ImdHeader.read(path)
        if self.check_sender and not header.sender.is_supported:
            raise UnsupportedImdError(
                f"{path}: written by {header.sender.value}, "
                f"ili2c {'.'.join(map(str, Sender.MINIMUM_ILI2C))} or newer needed, "
                "compile the model again"
            )
        *tried, last = self.candidates(header.sender)
        for version in tried:
            try:
                return self.read_as(path, version, header, self.STRICT)
            except (ParserError, UnsupportedImdError):
                continue
        try:
            return self.read_as(
                path, last, header, self.STRICT if self.strict else self.LENIENT
            )
        except ParserError as error:
            raise UnsupportedImdError(
                f"{path}: content of no known version of {CoreSpecBuilder.model_name}: {error}"
            ) from error

    def read_as(
        self,
        path: str | Path,
        version: MetamodelVersion,
        header: ImdHeader,
        parser_config: ParserConfig,
    ) -> Imd:
        """
        Reads an IMD as a metamodel version.

        Args:
            path: The path of the IMD.
            version: The metamodel version.
            header: The header of the IMD, read already.
            parser_config: How strictly xsdata reads.

        Returns:
            The IMD with its core objects.
        """
        builder = self.builder(version)
        transfer = builder.classes.read(path, XsdataBackend(parser_config=parser_config))
        return Imd(version, header, builder.baskets(transfer))
