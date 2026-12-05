"""
How an IMD encodes the core classes of a metamodel version: the rules of the XTF 2.4 encoding
(refman 2.4, 4.3) applied to the metamodel. The core holds what IlisMeta16 defines, the
encoding is computed from it, once per class:

- which association is embedded and in which class its role is written (4.3.9)
- the elements of the transfer of a class in their order (4.3.7): per extension level the
  attributes in their order, then the roles embedded at that level sorted by name; a link
  object has its roles first, then its attributes
- which classes have objects of their own in the basket: classes and link objects, not the
  embedded associations and not the structures
- which objects have a tid (4.3.7): every object of a class, a link object only with an OID

Usage:
    encoding = ImdEncoding(MetamodelVersion.V2022_10_10)
    names = [element.name for element in encoding.transfer_fields(Model)]
"""

from dataclasses import dataclass, fields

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

# a field of a core class: python name and IlisMeta16 metadata
NamedField = tuple[str, IlisMeta16Field]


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
    The encoding of the core classes of a metamodel version in an IMD, computed once per
    class when it is created.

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
        classes = list(self.core_classes.values())
        self._own_fields = {cls: self.compute_own_fields(cls) for cls in classes}
        self._roles = {
            cls: [
                (name, description)
                for name, description in cls.ilismeta16_fields(version)
                if description.kind == FieldKind.ROLE
            ]
            for cls in classes
        }
        self._attributes = {
            cls: [
                (name, description)
                for name, description in self._own_fields[cls]
                if description.kind != FieldKind.ROLE
            ]
            for cls in classes
        }
        self._foreign_fields = {cls: self.compute_foreign_fields(cls) for cls in classes}
        self._embedding = {cls: self.compute_embedding(cls) for cls in classes}
        self._embedded_roles: dict[str, list[TransferField]] = {}
        for embedding in self._embedding.values():
            for carrier, embedded_role in embedding:
                self._embedded_roles.setdefault(carrier, []).append(embedded_role)
        for embedded_roles in self._embedded_roles.values():
            embedded_roles.sort(key=lambda role: role.name)
        self._transfer_fields: dict[type[CoreObject], list[TransferField]] = {}
        for core_class in classes:
            self.transfer_fields(core_class)

    @staticmethod
    def description(core_class: type[CoreObject]) -> IlisMeta16Class:
        """
        What a core class is in IlisMeta16, it has to be one of its classes.

        Raises:
            TypeError: If the class is a python base only (e.g. `IdentifiedObject`).
        """
        if core_class.ilismeta16 is None:
            raise TypeError(f"{core_class.__name__} is no class of IlisMeta16")
        return core_class.ilismeta16

    def has_class(self, core_class: type[CoreObject]) -> bool:
        """If the core class is a class of the metamodel version."""
        description = core_class.ilismeta16
        return (
            description is not None and self.core_classes.get(description.name) is core_class
        )

    def compute_own_fields(self, core_class: type[CoreObject]) -> list[NamedField]:
        """The fields the core class adds to its base, an extended one stays with the base."""
        base = core_class.ilismeta16_base()
        inherited = (
            {name for name, _ in base.ilismeta16_fields(self.version)} if base else set()
        )
        return [
            (name, description)
            for name, description in core_class.ilismeta16_fields(self.version)
            if name not in inherited
        ]

    def own_fields(self, core_class: type[CoreObject]) -> list[NamedField]:
        """The fields the core class adds to its base, an extended one stays with the base."""
        return self._own_fields[core_class]

    def roles(self, association: type[CoreObject]) -> list[NamedField]:
        """The roles of an association, empty for any other class."""
        return self._roles[association]

    def attributes(self, core_class: type[CoreObject]) -> list[NamedField]:
        """The own fields of a class without the roles: attributes, structures, references."""
        return self._attributes[core_class]

    def compute_foreign_fields(self, core_class: type[CoreObject]) -> list[str]:
        """The python names of the fields of the core class which are not in the version."""
        return [
            dataclass_field.name
            for dataclass_field in fields(core_class)  # type: ignore[arg-type]
            if (description := IlisMeta16Field.of(dataclass_field)) is not None
            and self.version not in description.versions
        ]

    def foreign_fields(self, core_class: type[CoreObject]) -> list[str]:
        """The python names of the fields of the core class which are not in the version."""
        return self._foreign_fields[core_class]

    # embedding of associations (refman 2.4, 4.3.9)

    def compute_embedding(
        self, core_class: type[CoreObject]
    ) -> list[tuple[str, TransferField]]:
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

    def embedding(self, core_class: type[CoreObject]) -> list[tuple[str, TransferField]]:
        """Where an association is embedded, see `compute_embedding`."""
        return self._embedding[core_class]

    def in_topic(self, targets: tuple[str, ...], association: IlisMeta16Class) -> bool:
        """
        If the target classes of a role are in the topic of the association. An association
        can only be embedded in a class of its own topic, the other one may be in another
        basket.

        Args:
            targets: The names of the target classes of the role.
            association: What the association is in IlisMeta16.

        Returns:
            True if all targets are in the topic of the association.
        """
        return all(
            self.description(self.core_classes[target]).topic == association.topic
            for target in targets
        )

    def is_embedded(self, core_class: type[CoreObject]) -> bool:
        """If the class is an association embedded in the object of one role."""
        return bool(self._embedding[core_class])

    def written_role(self, association: type[CoreObject]) -> str | None:
        """The python name of the role written of an embedded association, None if not."""
        embedding = self._embedding[association]
        return embedding[0][1].name if embedding else None

    def embedded_roles(self, core_class: type[CoreObject]) -> list[TransferField]:
        """The roles embedded at the extension level of the class, sorted by name."""
        return self._embedded_roles.get(self.description(core_class).name, [])

    def has_link(self, association: type[CoreObject]) -> bool:
        """If the association is embedded and has attributes, they are written in its role."""
        return self.is_embedded(association) and bool(self.attributes(association))

    def embedded_links(self) -> list[type[CoreObject]]:
        """The embedded associations with attributes, they are written in the role."""
        return [
            core_class
            for core_class in self.core_classes.values()
            if self.has_link(core_class)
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

    def compute_transfer_fields(self, core_class: type[CoreObject]) -> list[TransferField]:
        """The elements of the transfer of the class, the ones of its bases first."""
        base = core_class.ilismeta16_base()
        inherited = self.transfer_fields(base) if base else []
        return inherited + self.own_transfer_fields(core_class)

    def transfer_fields(self, core_class: type[CoreObject]) -> list[TransferField]:
        """The elements of the transfer of the class, see `compute_transfer_fields`."""
        if core_class not in self._transfer_fields:
            self._transfer_fields[core_class] = self.compute_transfer_fields(core_class)
        return self._transfer_fields[core_class]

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
