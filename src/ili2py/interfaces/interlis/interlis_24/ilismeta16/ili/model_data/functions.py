"""
IlisMeta16, TOPIC ModelData, the section

    /** Functions
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    Strongness,
    attribute,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    MetaElement,
)


@dataclass(kw_only=True)
class FunctionDef(MetaElement, kind=ClassKind.CLASS):
    """
    A FUNCTION. MetaElement.Name := FunctionName as defined in the INTERLIS-Model

    Attributes:
        Explanation: The explanation.
    """

    Explanation: str | None = attribute()


@dataclass(kw_only=True)
class LocalFType(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The type defined within a function.

    Attributes:
        LFTParent: The function.
        LocalType: The type.
    """

    LFTParent: ElementRef = role(target="FunctionDef", strongness=Strongness.COMPOSITION)
    LocalType: ElementRef = role(target="Type", cardinality=(0, 1))


@dataclass(kw_only=True)
class ResultType(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The type of the result of a function.

    Attributes:
        Function: The function.
        ResultType: The type.
    """

    Function: ElementRef = role(target="FunctionDef")
    ResultType: ElementRef = role(target="Type", external=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class Argument(MetaElement, kind=ClassKind.CLASS):
    """
    A formal argument of a function. MetaElement.Name := ArgumentName as defined in the
    INTERLIS-Model

    Attributes:
        Kind: A type, an enumeration value or an enumeration tree value.
    """

    class KindEnum(StrEnum):
        Type = "Type"
        EnumVal = "EnumVal"
        EnumTreeVal = "EnumTreeVal"

    Kind: KindEnum = attribute(mandatory=True)


@dataclass(kw_only=True)
class FormalArgument(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The formal arguments of a function, ORDERED.

    Attributes:
        Function: The function.
        Argument: The argument.
    """

    Function: ElementRef = role(target="FunctionDef", strongness=Strongness.COMPOSITION)
    Argument: ElementRef = role(target="Argument", ordered=True)


@dataclass(kw_only=True)
class ArgumentType(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The type of an argument of the kind Type.

    Attributes:
        Argument: The argument.
        Type: The type.
    """

    Argument: ElementRef = role(target="Argument")
    Type: ElementRef = role(target="Type", external=True, cardinality=(0, 1))
