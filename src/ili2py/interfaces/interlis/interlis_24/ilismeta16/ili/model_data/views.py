"""
IlisMeta16, TOPIC ModelData, the section

    /** Views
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
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import Class
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Expression


@dataclass(kw_only=True)
class View(Class, kind=ClassKind.CLASS):
    """
    A VIEW.

    Attributes:
        FormationKind: How it is formed, a value of a sub enumeration is written with its
            path (`Aggregation.All`).
        FormationParameter: The parameters of the formation, PathOrInspFactor only.
            Aggr.Equal: UniqueEl, Inspection: Attributepath
        Where: The WHERE condition.
        Transient: If it is TRANSIENT, ili2c does not write it when false.
    """

    class FormationKindEnum(StrEnum):
        Projection = "Projection"
        Join = "Join"
        Union = "Union"
        Aggregation_All = "Aggregation.All"
        Aggregation_Equal = "Aggregation.Equal"
        Inspection_Normal = "Inspection.Normal"
        Inspection_Area = "Inspection.Area"

    FormationKind: FormationKindEnum = attribute(mandatory=True)
    FormationParameter: list[Expression] = structure(collection=Collection.LIST)
    Where: Expression | None = structure()
    Transient: bool = attribute(mandatory=True, default=False)


@dataclass(kw_only=True)
class RenamedBaseView(ExtendableME, kind=ClassKind.CLASS):
    """
    A base view of a view, with the name it has there. MetaElement.Name := Name as defined
    in the INTERLIS-Model

    Attributes:
        OrNull: If it is OR NULL.
    """

    OrNull: bool | None = attribute()


@dataclass(kw_only=True)
class BaseViewDef(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The base views of a view, ORDERED.

    Attributes:
        View: The view.
        RenamedBaseView: The base view.
    """

    View: ElementRef = role(target="View", strongness=Strongness.COMPOSITION)
    RenamedBaseView: ElementRef = role(target="RenamedBaseView", ordered=True)


@dataclass(kw_only=True)
class BaseViewRef(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The view or class of a base view.

    Attributes:
        RenamedBaseView: The base view.
        BaseView: The view or class.
    """

    RenamedBaseView: ElementRef = role(target="RenamedBaseView")
    BaseView: ElementRef = role(target="Class", external=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class DerivedAssoc(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The view an association is derived from.

    Attributes:
        DeriAssoc: The association.
        View: The view.
    """

    DeriAssoc: ElementRef = role(target="Class")
    View: ElementRef = role(target="View", external=True, cardinality=(0, 1))
