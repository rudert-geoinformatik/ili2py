"""
Reads an IMD (ili2c `-oIMD16`) into core objects. The IMD is read with the runtime classes of
its metamodel version (`runtime.ImdRuntime`), then each runtime object becomes the core object
of its class: the tid its OID, a reference an `ElementRef`, an embedded role a link object of
its association (refman 2.4, 4.3.9.1), the order of the link objects of an ORDERED role the one
of their `order_pos`.

Before the content the header is checked: an XTF 2.4 transfer of IlisMeta16, written by ili2c
5.6.9 or newer (older ones are wrong in places, other senders are accepted). The metamodel
version is not in the IMD (the header names the model only): ili2c writes its own compile of
IlisMeta16 (`2024-01-10ceis`), the IMD of another sender is read as the published one
(`2022-10-10`) if it holds nothing of ili2c's additions.

Usage:
    imd = ImdReader().read("Model.imd")
    models = [element for element in imd.objects() if isinstance(element, Model)]
"""

from collections.abc import Iterator
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar

from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.parsers.config import ParserConfig

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.encoding import TransferField
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.runtime import (
    EnumeratedField,
    ImdRuntime,
)
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.spec_builder import CoreSpecBuilder
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.transfer import (
    Imd,
    ImdBasket,
    ImdHeader,
    Sender,
    UnsupportedImdError,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    FieldKind,
    IdentifiedObject,
    IlisMeta16Field,
    MetamodelVersion,
)
from ili2py.readers.xtf.xsdata_backend import XsdataBackend


class CoreObjectBuilder:
    """
    Turns the runtime objects of an IMD into core objects, see the module docstring.

    Attributes:
        runtime: The runtime classes of the metamodel version of the IMD.
    """

    def __init__(self, runtime: ImdRuntime):
        """
        Args:
            runtime: The runtime classes of the metamodel version of the IMD.
        """
        self.runtime = runtime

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
            basket = ImdBasket(runtime_basket.bid, self.runtime.topics[type(runtime_basket)])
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
        core_class = self.runtime.core_classes[type(element)]
        values = self.values(self.runtime.stored_fields(core_class), element)
        if issubclass(core_class, IdentifiedObject):
            values["oid"] = element.tid
        return self.create(core_class, values, getattr(element, "tid", None))

    def values(self, fields: list[EnumeratedField], element: Any) -> dict[str, Any]:
        """
        The core values of the fields of a runtime object, without the empty ones: the core
        class has its defaults for them.

        Args:
            fields: The fields stored in the element, with their core enumerations.
            element: The runtime object.

        Returns:
            The core values by python name.
        """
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
            self.runtime.version, value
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
        core_class = self.runtime.core_classes[type(element)]
        for embedded in self.runtime.encoding.transfer_fields(core_class):
            if not embedded.embedded:
                continue
            reference = getattr(element, embedded.name)
            if reference is not None:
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
            for name, _ in self.runtime.encoding.roles(association)
        }
        link = getattr(reference, "link", None)
        if link is not None:
            values.update(self.values(self.runtime.link_attributes(association), link))
        return self.create(association, values, None)

    def position(self, element: Any) -> int | None:
        """The `order_pos` of a link object, None for any other object or without one."""
        core_class = self.runtime.core_classes[type(element)]
        encoding = self.runtime.encoding
        if encoding.description(core_class).kind != ClassKind.ASSOCIATION:
            return None
        return next(
            (
                reference.order_pos
                for name, _ in encoding.roles(core_class)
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
            groups.setdefault(self.runtime.ordered_by(objects[index]), []).append(index)
        for indices in groups.values():
            in_order = [objects[index] for index in sorted(indices, key=positions.__getitem__)]
            for index, link in zip(indices, in_order, strict=True):
                objects[index] = link

    @staticmethod
    def create(core_class: type[CoreObject], values: dict[str, Any], tid: str | None) -> Any:
        """
        Creates a core object. The core class is strict on MANDATORY values, so a missing one
        shows up here and tells the IMD is none ili2py can read.

        Args:
            core_class: The core class.
            values: The core values by python name.
            tid: The tid of the element, only to name it in the error.

        Returns:
            The core object.

        Raises:
            UnsupportedImdError: If a MANDATORY value is missing.
        """
        try:
            return core_class(**values)
        except TypeError as error:
            raise UnsupportedImdError(f"{core_class.__name__} {tid or ''}: {error}") from error


class ImdReader:
    """
    Reads IMDs into core objects, see the module docstring.

    Usage:
        imd = ImdReader(strict=False, check_sender=False).read("old.imd")

    Attributes:
        strict: If the IMD is read strictly: an element, attribute or value the metamodel
            version does not know fails. Otherwise they are skipped.
        check_sender: If IMDs of ili2c older than 5.6.9 are rejected, they are wrong in places.
    """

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

    @staticmethod
    def read_as(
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
        runtime = ImdRuntime.of(version)
        transfer = runtime.classes.read(path, XsdataBackend(parser_config=parser_config))
        return Imd(version, header, CoreObjectBuilder(runtime).baskets(transfer))
