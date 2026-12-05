"""
IlisMeta16, TOPIC ModelData, the section

    /** References and associations
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    Collection,
    CoreObject,
    ElementRef,
    Strongness,
    attribute,
    role,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import (
    DomainType,
    Expression,
    Multiplicity,
)


@dataclass(kw_only=True)
class ClassRelatedType(DomainType, kind=ClassKind.CLASS, abstract=True):
    """A type related to classes, its classes are given by BaseClass and ClassRestriction."""


@dataclass(kw_only=True)
class BaseClass(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A class a class related type is related to.

    Attributes:
        CRT: The class related type.
        BaseClass: The class.
    """

    CRT: ElementRef = role(target="ClassRelatedType")
    BaseClass: ElementRef = role(target="Class", external=True)


@dataclass(kw_only=True)
class ClassRestriction(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A class the base class of a class related type is restricted to.

    Attributes:
        CRTR: The class related type.
        ClassRestriction: The class allowed.
    """

    CRTR: ElementRef = role(target="ClassRelatedType")
    ClassRestriction: ElementRef = role(target="Class", external=True)


@dataclass(kw_only=True)
class ReferenceType(ClassRelatedType, kind=ClassKind.CLASS):
    """
    A REFERENCE TO attribute type.

    Attributes:
        External: If it is EXTERNAL.
    """

    External: bool = attribute(mandatory=True)


@dataclass(kw_only=True)
class Role(ReferenceType, kind=ClassKind.CLASS):
    """
    A role of an association. MetaElement.Name := RoleName as defined in the INTERLIS-Model

    Attributes:
        Strongness: Association (`--`), aggregation (`-<>`) or composition (`-<#>`).
        Ordered: If it is ORDERED.
        Multiplicity: The cardinality.
        Derivates: The expressions it is derived from.
        EmbeddedTransfer: If it is written in the object of the other role.
    """

    class StrongnessEnum(StrEnum):
        Assoc = "Assoc"
        Aggr = "Aggr"
        Comp = "Comp"

    Strongness: StrongnessEnum = attribute(mandatory=True)
    Ordered: bool = attribute(mandatory=True)
    Multiplicity: "Multiplicity | None" = structure()
    Derivates: list[Expression] = structure(collection=Collection.LIST)
    EmbeddedTransfer: bool = attribute(mandatory=True)


@dataclass(kw_only=True)
class AssocRole(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The roles of an association, ORDERED.

    Attributes:
        Association: The association.
        Role: The role.
    """

    Association: ElementRef = role(target="Class", strongness=Strongness.COMPOSITION)
    Role: ElementRef = role(target="Role", ordered=True)


@dataclass(kw_only=True)
class ExplicitAssocAccess(ExtendableME, kind=ClassKind.CLASS):
    """An explicit association access of a class."""


@dataclass(kw_only=True)
class ExplicitAssocAcc(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The explicit association accesses of a class, ORDERED.

    Attributes:
        AssocAccOf: The class.
        ExplicitAssocAcc: The explicit association access.
    """

    AssocAccOf: ElementRef = role(target="Class", strongness=Strongness.COMPOSITION)
    ExplicitAssocAcc: ElementRef = role(target="ExplicitAssocAccess", ordered=True)


@dataclass(kw_only=True)
class AssocAccOrigin(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The role an explicit association access starts from.

    Attributes:
        UseAsOrigin: The explicit association access.
        OriginRole: The role.
    """

    UseAsOrigin: ElementRef = role(target="ExplicitAssocAccess")
    OriginRole: ElementRef = role(target="Role", cardinality=(1, 1))


@dataclass(kw_only=True)
class AssocAccTarget(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The role an explicit association access goes to.

    Attributes:
        UseAsTarget: The explicit association access.
        TargetRole: The role.
    """

    UseAsTarget: ElementRef = role(target="ExplicitAssocAccess")
    TargetRole: ElementRef = role(target="Role", cardinality=(0, 1))


@dataclass(kw_only=True)
class AssocAcc(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A role or explicit association access a class can be accessed by.

    Attributes:
        Class: The class.
        AssocAcc: The role or explicit association access.
    """

    Class: ElementRef = role(target="Class")
    AssocAcc: ElementRef = role(target=("Role", "ExplicitAssocAccess"))
