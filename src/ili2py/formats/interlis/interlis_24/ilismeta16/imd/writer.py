"""
Writes core objects as an IMD, the inverse of `reader`: each core object becomes the runtime
object of its class (`runtime.ImdRuntime`, shared with the reader), the runtime classes write
the XTF.
The OID becomes the tid, an `ElementRef` a reference, the link object of an embedded
association its role in the object of the other role (refman 2.4, 4.3.9.1).

What the core does not hold is computed as ili2c does it:

- `order_pos` of an ORDERED role: the position of the link object among the ones of its
  object, in the order of the core objects. The attributes of a class (`ClassAttr`) have the
  position of the attribute in the transfer order of the class (`TransferElement`), the
  inherited attributes and roles counted.
- the tid of an object without OID (NO OID, `Translation`): `<CLASS>.<model>`, the model taken
  from the basket id `MODEL.<model>`, valid within the transfer only.

Empty BAG / LIST are not written. A core object which is none of the metamodel version (its
class, a field with a value, an enumeration value) is rejected (`ImdContentError`).

Written again, an IMD of ili2c differs from it (the round trip of the test IMDs, in both
metamodel versions):

- MANDATORY values ili2c does not write on some of its paths are written, the core has them
  (defaults): `Generic`, `Abstract`, `Final` of types reached without their attribute and of
  `RenamedBaseView`, `Generic` of `AnyOIDType`, `Transient` of `View`, `Mandatory` of a
  `MultiValue` (ili2c `Imd16Generator`)
- the form: xsdata indents and writes an empty element as `<a/>`, ili2c writes an object per
  line without indentation, `<a></a>`, and declares the prefixes `geom` and `xsi` too
- the link objects of an embedded association are in the core after the object holding their
  role: an IMD of another writer, which writes them elsewhere, comes back in that order

Usage:
    imd = ImdReader().read("Model.imd")
    with open("Model.copy.imd", "w", encoding="utf-8") as out:
        ImdWriter().write(imd, out)
"""

from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from io import TextIOBase
from typing import Any

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.encoding import (
    ImdEncoding,
    TransferField,
)
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.runtime import ImdRuntime
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.transfer import Imd, ImdBasket
from ili2py.interfaces.interlis import interlis_24
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    CoreObject,
    ElementRef,
    FieldKind,
    IdentifiedObject,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import ClassAttr
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.easy_transfer import (
    TransferElement,
)


class ImdContentError(ValueError):
    """A core object can not be written in the metamodel version of the IMD."""


@dataclass(frozen=True)
class EmbeddedKey:
    """
    Where the link object of an embedded association is written.

    Attributes:
        carrier: The OID of the object holding the role.
        association: The core class of the association.
        role: The python name of the role written.
    """

    carrier: str
    association: type[CoreObject]
    role: str


class RuntimeObjectBuilder:
    """
    Turns the core objects of one basket into runtime objects, see the module docstring.

    Attributes:
        runtime: The runtime classes of the metamodel version of the IMD.
        basket: The basket.
        embedded: The link object of each embedded role.
        positions: The `order_pos` of each link object of an ORDERED role, key is its id.
    """

    def __init__(self, runtime: ImdRuntime, basket: ImdBasket):
        """
        Args:
            runtime: The runtime classes of the metamodel version of the IMD.
            basket: The basket to write.
        """
        self.runtime = runtime
        self.basket = basket
        self.embedded: dict[EmbeddedKey, CoreObject] = {}
        self.positions: dict[int, int] = {}
        self.index_embedded()
        self.number_ordered()

    @property
    def encoding(self) -> ImdEncoding:
        """The encoding of the metamodel version."""
        return self.runtime.encoding

    # what the core does not hold

    def index_embedded(self) -> None:
        """
        Finds the object each link object of an embedded association is written in.

        Raises:
            ImdContentError: If an object holds more than one link object of a role, or an
                object is none of the metamodel version (`check`).
        """
        for core_object in self.basket.objects:
            self.check(core_object)
            association = type(core_object)
            written = self.encoding.written_role(association)
            if written is None:
                continue
            carrier = next(
                getattr(core_object, name)
                for name, _ in self.encoding.roles(association)
                if name != written
            )
            key = EmbeddedKey(carrier.oid, association, written)
            if self.embedded.setdefault(key, core_object) is not core_object:
                raise ImdContentError(
                    f"{key.carrier} holds more than one {key.role} of {association.__name__}, "
                    "the role allows one"
                )

    def number_ordered(self) -> None:
        """
        The `order_pos` of the link objects of ORDERED roles: their position among the link
        objects of their object, the attributes of a class their position in the transfer
        order of the class.
        """
        counts: dict[tuple, int] = defaultdict(int)
        transfer_order: dict[tuple[str, str], int] = {}
        for core_object in self.basket.objects:
            if not self.runtime.has_ordered_role(type(core_object)):
                continue
            owner = self.runtime.ordered_by(core_object)
            counts[owner] += 1
            self.positions[id(core_object)] = counts[owner]
            if isinstance(core_object, TransferElement):
                key = (core_object.TransferClass.oid, core_object.TransferElement.oid)
                transfer_order[key] = counts[owner]
        for core_object in self.basket.objects:
            if isinstance(core_object, ClassAttr):
                key = (core_object.AttrParent.oid, core_object.ClassAttribute.oid)
                if key in transfer_order:
                    self.positions[id(core_object)] = transfer_order[key]

    def check(self, core_object: CoreObject) -> None:
        """
        Checks that a core object is one of the metamodel version: its class is in it and it
        has no value in a field which is not.

        Raises:
            ImdContentError: If the object can not be written in the version.
        """
        core_class = type(core_object)
        version = self.runtime.version
        if not self.encoding.has_class(core_class):
            raise ImdContentError(f"{core_class.__name__} is no class of {version}")
        for name in self.encoding.foreign_fields(core_class):
            if getattr(core_object, name) not in (None, []):
                raise ImdContentError(f"{core_class.__name__}.{name} is no field of {version}")

    def tid(self, core_object: CoreObject) -> str | None:
        """
        The tid of an object: its OID, `<CLASS>.<model>` for an object of a class without
        OID, None for a link object without OID.
        """
        if isinstance(core_object, IdentifiedObject):
            return core_object.oid
        description = self.encoding.description(type(core_object))
        if not self.encoding.has_tid(type(core_object)):
            return None
        return f"{description.name.upper()}.{self.basket.bid.removeprefix('MODEL.')}"

    # the runtime objects

    def runtime_basket(self) -> Any:
        """The runtime basket with the objects of the basket, the embedded links in them."""
        basket_class = self.runtime.runtime_class(self.runtime.basket_key(self.basket.topic))
        return basket_class(
            elements=[
                self.runtime_object(core_object)
                for core_object in self.basket.objects
                if self.encoding.in_basket(type(core_object))
            ],
            bid=self.basket.bid,
        )

    def runtime_object(self, core_object: CoreObject) -> Any:
        """
        The runtime object of a core object of a class, structure or link object, with the
        roles embedded in it.

        Args:
            core_object: The core object.

        Returns:
            The runtime object.
        """
        core_class = type(core_object)
        values = {
            field.name: self.value(core_object, field)
            for field in self.encoding.transfer_fields(core_class)
        }
        tid = self.tid(core_object)
        if tid is not None:
            values["tid"] = tid
        return self.runtime.runtime_class_of(core_class)(**values)

    def value(self, core_object: CoreObject, field: TransferField) -> Any:
        """
        The runtime value of an element of the transfer of a core object, None if empty.

        Args:
            core_object: The core object.
            field: The element of the transfer, a field or a role embedded in the object.

        Returns:
            The runtime value.

        Raises:
            ImdContentError: If an enumeration value is none of the metamodel version.
        """
        if field.embedded:
            return self.embedded_role(core_object, field)
        value = getattr(core_object, field.name)
        kind = field.description.kind
        if value is None or value == []:
            return None
        if kind in (FieldKind.REFERENCE, FieldKind.ROLE):
            position = (
                self.positions.get(id(core_object)) if field.description.ordered else None
            )
            return self.reference(value, position)
        if kind == FieldKind.STRUCTURE:
            return self.structure(field, value)
        if isinstance(value, Enum):
            if not field.description.has_value(self.runtime.version, value.value):
                raise ImdContentError(
                    f"{field.owner.__name__}.{field.name}: '{value.value}' is no value of "
                    f"{self.runtime.version}"
                )
            return self.runtime.enumeration_class(field.owner, type(value))(value.value)
        return value

    def reference(self, value: ElementRef, position: int | None) -> Any:
        """
        A reference to an element, with its position if ORDERED.

        Args:
            value: The reference of the core.
            position: The `order_pos`, None if the role is not ORDERED.

        Returns:
            The runtime reference.
        """
        return self.runtime.reference_class()(ref=value.oid, order_pos=position)

    def structure(self, field: TransferField, value: Any) -> Any:
        """
        The element of a structure attribute holding the structure elements, each of them
        checked as any core object.

        Args:
            field: The structure attribute.
            value: A structure element or the list of them (BAG / LIST).

        Returns:
            The runtime element of the attribute.
        """
        wrapper = self.runtime.structure_class(field.owner, field.name)
        items = value if isinstance(value, list) else [value]
        for item in items:
            self.check(item)
        if isinstance(value, list):
            return wrapper(struct_content=[self.runtime_object(item) for item in value])
        return wrapper(struct_content=self.runtime_object(value))

    def embedded_role(self, carrier: CoreObject, field: TransferField) -> Any:
        """
        The embedded role of the link object written in the carrier, with the attributes of
        the link (if it has any) and its `order_pos`, None if the carrier holds none.

        Args:
            carrier: The core object the role is written in.
            field: The embedded role.

        Returns:
            The runtime reference of the role.
        """
        key = EmbeddedKey(carrier.oid, field.owner, field.name)  # type: ignore[attr-defined]
        link = self.embedded.get(key)
        if link is None:
            return None
        reference = getattr(link, field.name)
        position = self.positions.get(id(link))
        if not self.encoding.has_link(field.owner):
            return self.reference(reference, position)
        attributes = {
            name: self.value(link, TransferField(name, description, field.owner))
            for name, description in self.encoding.attributes(field.owner)
        }
        link_class = self.runtime.runtime_class_of(field.owner)
        return self.runtime.reference_class(field.owner)(
            ref=reference.oid,
            order_pos=position,
            # ili2c writes no link element without values
            link=link_class(**attributes)
            if any(value is not None for value in attributes.values())
            else None,
        )


class ImdWriter:
    """
    Writes an IMD of core objects, see the module docstring.

    Usage:
        ImdWriter().write(imd, out)
    """

    @staticmethod
    def namespaces(runtime: ImdRuntime) -> dict[str | None, str]:
        """The prefixes ili2c writes: `ili` and the model name."""
        builder = runtime.builder
        return {"ili": interlis_24.namespace_map["ili"], builder.model_name: builder.namespace}

    def write(self, imd: Imd, out: TextIOBase) -> None:
        """
        Writes an IMD.

        Args:
            imd: The IMD with its core objects.
            out: The text stream to write to.

        Raises:
            ImdContentError: If a core object can not be written in the metamodel version.
        """
        runtime = ImdRuntime.of(imd.version)
        envelope = runtime.envelope_class
        header = envelope("HeaderSection")(
            models=envelope("ModelsType")(
                choice=[envelope("Model")(name=model) for model in imd.header.models]
            ),
            sender=imd.header.sender.value,
        )
        data = envelope("DataSection")(
            baskets=[
                RuntimeObjectBuilder(runtime, basket).runtime_basket()
                for basket in imd.baskets
            ]
        )
        transfer = runtime.classes.transfer(headersection=header, datasection=data)
        runtime.classes.write(transfer, out, self.namespaces(runtime))
