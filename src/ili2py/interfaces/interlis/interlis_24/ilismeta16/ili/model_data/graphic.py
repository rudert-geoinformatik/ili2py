"""
IlisMeta16, TOPIC ModelData, the section

    /** Graphic
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    Collection,
    CoreObject,
    ElementRef,
    Strongness,
    reference,
    role,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Expression


@dataclass(kw_only=True)
class Graphic(ExtendableME, kind=ClassKind.CLASS):
    """
    A GRAPHIC. MetaElement.Name := Name as defined in the INTERLIS-Model

    Attributes:
        Where: The WHERE condition.
    """

    Where: Expression | None = structure()


@dataclass(kw_only=True)
class GraphicBase(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The class or view a graphic is based on.

    Attributes:
        Graphic: The graphic.
        Base: The class or view.
    """

    Graphic: ElementRef = role(target="Graphic")
    Base: ElementRef = role(target="Class", external=True, cardinality=(0, 1))


@dataclass(kw_only=True)
class SignParamAssignment(CoreObject, kind=ClassKind.STRUCTURE):
    """
    The assignment of a parameter of a sign.

    Attributes:
        Param: The parameter.
        Assignment: The value.
    """

    Param: ElementRef = reference(target="AttrOrParam", external=True, mandatory=True)
    Assignment: Expression | None = structure()


@dataclass(kw_only=True)
class CondSignParamAssignment(CoreObject, kind=ClassKind.STRUCTURE):
    """
    The assignments of the parameters of a sign under a condition.

    Attributes:
        Where: The condition.
        Assignments: The assignments.
    """

    Where: Expression | None = structure()
    Assignments: list[SignParamAssignment] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class DrawingRule(ExtendableME, kind=ClassKind.CLASS):
    """
    A drawing rule of a graphic. MetaElement.Name := Name as defined in the INTERLIS-Model

    Attributes:
        Rule: The conditional assignments.
    """

    Rule: list[CondSignParamAssignment] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class GraphicRule(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The drawing rules of a graphic.

    Attributes:
        Graphic: The graphic.
        DrawingRule: The drawing rule.
    """

    Graphic: ElementRef = role(target="Graphic", strongness=Strongness.COMPOSITION)
    DrawingRule: ElementRef = role(target="DrawingRule")


@dataclass(kw_only=True)
class SignClass(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The sign class of a drawing rule.

    Attributes:
        DrawingRule: The drawing rule.
        Class: The sign class.
    """

    DrawingRule: ElementRef = role(target="DrawingRule")
    Class: ElementRef = role(target="Class", cardinality=(0, 1))
