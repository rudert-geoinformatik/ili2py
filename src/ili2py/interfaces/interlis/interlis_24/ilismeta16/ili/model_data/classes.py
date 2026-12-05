"""
IlisMeta16, TOPIC ModelData, the section

    /** Classes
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
    Expression,
    Multiplicity,
    Type,
)


@dataclass(kw_only=True)
class Class(Type, kind=ClassKind.CLASS):
    """
    A structure, class, view or association. MetaElement.Name := StructureName, ClassName,
    AssociationName, ViewName as defined in the INTERLIS-Model

    Attributes:
        Kind: What it is.
        Multiplicity: The cardinality, for associations only.
        EmbeddedRoleTransfer: If the roles of the association are embedded.
        ili1OptionalTable: If the table is OPTIONAL, INTERLIS 1 only.
    """

    class KindEnum(StrEnum):
        Structure = "Structure"
        Class = "Class"
        View = "View"
        Association = "Association"

    Kind: KindEnum = attribute(mandatory=True)
    Multiplicity: "Multiplicity | None" = structure()
    EmbeddedRoleTransfer: bool = attribute(mandatory=True)
    ili1OptionalTable: bool | None = attribute()


@dataclass(kw_only=True)
class AttrOrParam(ExtendableME, kind=ClassKind.CLASS):
    """
    An attribute or a parameter. MetaElement.Name := AttributeName, ParameterName as defined
    in the INTERLIS-Model

    Attributes:
        SubdivisionKind: The SUBDIVISION of a line attribute, defined for attributes only.
        Transient: If it is TRANSIENT, defined for attributes only.
        Derivates: The expressions it is derived from.
    """

    class SubdivisionKindEnum(StrEnum):
        NoSubDiv = "NoSubDiv"
        SubDiv = "SubDiv"
        ContSubDiv = "ContSubDiv"

    SubdivisionKind: SubdivisionKindEnum | None = attribute()
    Transient: bool | None = attribute()
    Derivates: list[Expression] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class ClassConstraint(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The constraints of a class (2.4).

    Attributes:
        ToClass: The class.
        Constraint: The constraint.
    """

    ToClass: ElementRef = role(target="Class", strongness=Strongness.COMPOSITION)
    Constraint: ElementRef = role(target="Constraint")


@dataclass(kw_only=True)
class LocalType(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The types defined within an attribute or parameter.

    Attributes:
        LTParent: The attribute or parameter.
        LocalType: The type.
    """

    LTParent: ElementRef = role(target="AttrOrParam", strongness=Strongness.COMPOSITION)
    LocalType: ElementRef = role(target="Type")


@dataclass(kw_only=True)
class AttrOrParamType(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The type of an attribute or parameter.

    Attributes:
        AttrOrParam: The attribute or parameter.
        Type: The type.
    """

    AttrOrParam: ElementRef = role(target="AttrOrParam")
    Type: ElementRef = role(target="Type", external=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class ClassAttr(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The attributes of a class, ORDERED.

    Attributes:
        AttrParent: The class.
        ClassAttribute: The attribute.
    """

    AttrParent: ElementRef = role(target="Class", strongness=Strongness.COMPOSITION)
    ClassAttribute: ElementRef = role(target="AttrOrParam", ordered=True)


@dataclass(kw_only=True)
class ClassParam(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The parameters of a class, ORDERED.

    Attributes:
        ParamParent: The class.
        ClassParameter: The parameter.
    """

    ParamParent: ElementRef = role(target="Class", strongness=Strongness.COMPOSITION)
    ClassParameter: ElementRef = role(target="AttrOrParam", ordered=True)
