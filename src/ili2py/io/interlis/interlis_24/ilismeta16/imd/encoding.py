"""
How an IMD encodes the core classes of a metamodel version: the rules of the XTF 2.4 encoding
(refman 2.4, 4.3) applied to the metamodel. The core holds what IlisMeta16 defines, the
encoding is computed from it:

- which association is embedded and in which class its role is written (4.3.9)
- the elements of the transfer of a class in their order (4.3.7): per extension level the
  attributes in their order, then the roles embedded at that level sorted by name; a link
  object has its roles first, then its attributes
- which classes have objects of their own in the basket: classes and link objects, not the
  embedded associations and not the structures

Usage:
    encoding = ImdEncoding(MetamodelVersion.V2022_10_10)
    names = [element.name for element in encoding.transfer_elements(Model)]
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili import (  # noqa: F401
    model_data,
    model_translation,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    FieldKind,
    IlisMeta16Class,
    IlisMeta16Field,
    MetamodelVersion,
)


@dataclass(frozen=True)
class TransferField:
    """
    An element of the transfer of a class: one of its fields or a role embedded in it.

    Attributes:
        name: The python name of the field.
        description: The IlisMeta16 metadata of the field.
        owner: The core class of the field, the association for an embedded role.
        embedded: If it is a role embedded in the object of the other role (refman 2.4,
            4.3.9.1), the attributes of the association are written in it.
    """

    name: str
    description: IlisMeta16Field
    owner: type[CoreObject]
    embedded: bool = False


class ImdEncoding:
    """
    The encoding of the core classes of a metamodel version in an IMD.

    Attributes:
        version: The metamodel version.
        core_classes: The core classes of the version, key is the name in IlisMeta16.
    """

    def __init__(self, version: MetamodelVersion):
        """
        Args:
            version: The metamodel version.
        """
        self.version = version
        self.core_classes = {
            self.description(core_class).name: core_class
            for core_class in CoreObject.extensions(version)
        }
        self._embedded_roles: dict[str, list[TransferField]] = {}
        for core_class in self.core_classes.values():
            for carrier, embedded_role in self.embedding(core_class):
                self._embedded_roles.setdefault(carrier, []).append(embedded_role)

    @staticmethod
    def description(core_class: type[CoreObject]) -> IlisMeta16Class:
        """What a core class is in IlisMeta16, it has to be one of its classes."""
        if core_class.ilismeta16 is None:
            raise TypeError(f"{core_class.__name__} is no class of IlisMeta16")
        return core_class.ilismeta16

    @staticmethod
    def base(core_class: type[CoreObject]) -> type[CoreObject] | None:
        """The class of IlisMeta16 the core class extends, None if it extends none."""
        for base in core_class.__mro__[1:]:
            if issubclass(base, CoreObject) and base.ilismeta16 is not None:
                return base
        return None

    def own_fields(self, core_class: type[CoreObject]) -> list[tuple[str, IlisMeta16Field]]:
        """The fields the core class adds to its base, an extended one stays with the base."""
        base = self.base(core_class)
        inherited = (
            {name for name, _ in base.ilismeta16_fields(self.version)} if base else set()
        )
        return [
            (name, description)
            for name, description in core_class.ilismeta16_fields(self.version)
            if name not in inherited
        ]

    def roles(self, association: type[CoreObject]) -> list[tuple[str, IlisMeta16Field]]:
        """The roles of an association."""
        return [
            (name, description)
            for name, description in association.ilismeta16_fields(self.version)
            if description.kind == FieldKind.ROLE
        ]

    def attributes(self, core_class: type[CoreObject]) -> list[tuple[str, IlisMeta16Field]]:
        """The own fields of a class without the roles: attributes, structures, references."""
        return [
            (name, description)
            for name, description in self.own_fields(core_class)
            if description.kind != FieldKind.ROLE
        ]

    # embedding of associations (refman 2.4, 4.3.9)

    def embedding(self, core_class: type[CoreObject]) -> list[tuple[str, TransferField]]:
        """
        Where an association is embedded: always, unless it has more than two roles, both
        roles allow more than one object, it has an OID or its targets are in another topic.
        With one role allowing more than one object, the other role is written in the
        target of that one; with both allowing one, the first role in the target of the
        second, if that is in another topic in the target of the first.

        Args:
            core_class: The core class, only an association can be embedded.

        Returns:
            The name of each class the role is written in with the role, empty if the class
            is no association or not embedded.
        """
        description = self.description(core_class)
        roles = self.roles(core_class)
        if description.kind != ClassKind.ASSOCIATION or description.oid or len(roles) != 2:
            return []
        first, second = roles
        if first[1].many and second[1].many:
            return []
        if first[1].many or second[1].many:
            candidates = [(first, second) if first[1].many else (second, first)]
        else:
            candidates = [(second, first), (first, second)]
        for (_, carrier_role), (name, written) in candidates:
            if self.in_topic(carrier_role.targets, description):
                embedded_role = TransferField(name, written, core_class, embedded=True)
                return [(target, embedded_role) for target in carrier_role.targets]
        return []

    def in_topic(self, targets: tuple[str, ...], association: IlisMeta16Class) -> bool:
        """If the target classes of a role are in the topic of the association."""
        return all(
            self.description(self.core_classes[target]).topic == association.topic
            for target in targets
        )

    def is_embedded(self, core_class: type[CoreObject]) -> bool:
        """If the class is an association embedded in the object of one role."""
        return bool(self.embedding(core_class))

    def embedded_roles(self, core_class: type[CoreObject]) -> list[TransferField]:
        """The roles embedded at the extension level of the class, sorted by name."""
        name = self.description(core_class).name
        return sorted(self._embedded_roles.get(name, []), key=lambda role: role.name)

    def embedded_links(self) -> list[type[CoreObject]]:
        """The embedded associations with attributes, they are written in the role."""
        return [
            core_class
            for core_class in self.core_classes.values()
            if self.is_embedded(core_class) and self.attributes(core_class)
        ]

    # the transfer (refman 2.4, 4.3.7)

    def own_transfer_fields(self, core_class: type[CoreObject]) -> list[TransferField]:
        """
        The elements of the transfer the extension level of the class adds: the roles of a
        link object, the attributes, the roles embedded at the level. An embedded association
        has its attributes only, they are written in its role.
        """
        description = self.description(core_class)
        link_object = description.kind == ClassKind.ASSOCIATION and not self.is_embedded(
            core_class
        )
        roles = (
            [TransferField(name, role, core_class) for name, role in self.roles(core_class)]
            if link_object
            else []
        )
        attributes = [
            TransferField(name, attribute, core_class)
            for name, attribute in self.attributes(core_class)
        ]
        return roles + attributes + self.embedded_roles(core_class)

    def transfer_fields(self, core_class: type[CoreObject]) -> list[TransferField]:
        """The elements of the transfer of the class, the ones of its bases first."""
        base = self.base(core_class)
        inherited = self.transfer_fields(base) if base else []
        return inherited + self.own_transfer_fields(core_class)

    def has_tid(self, core_class: type[CoreObject]) -> bool:
        """
        If the objects of the class have a tid: every object of a class, a NO OID one too
        (valid within the transfer only), a link object only with an OID (refman 2.4, 4.3.7).
        """
        description = self.description(core_class)
        return description.kind == ClassKind.CLASS or description.oid

    def in_basket(self, core_class: type[CoreObject]) -> bool:
        """If the objects of the class are elements of the basket of its topic."""
        return self.description(core_class).has_objects and not self.is_embedded(core_class)
