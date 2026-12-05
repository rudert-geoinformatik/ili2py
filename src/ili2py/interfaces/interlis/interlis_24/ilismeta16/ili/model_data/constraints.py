"""
IlisMeta16, TOPIC ModelData, the section

    /** Constraints
     */

in the order of `IlisMeta16.ili`.

ili2c reshapes ExistenceDef: `2022-10-10` has an association (`ExistenceDefAssociation`),
`2024-01-10ceis` a structure in the constraint (`RequiredIn`), defined before it as there.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ILI2C_ADDITIONS,
    PUBLISHED_ONLY,
    ClassKind,
    Collection,
    CoreObject,
    ElementRef,
    Strongness,
    attribute,
    reference,
    role,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.expressions import (
    PathOrInspFactor,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import (
    Constraint,
    Expression,
)


@dataclass(kw_only=True)
class SimpleConstraint(Constraint, kind=ClassKind.CLASS):
    """
    A MANDATORY or plausibility constraint.

    Attributes:
        Kind: MANDATORY, plausibility with a lower (`<=`) or a higher (`>=`) percentage.
        Percentage: The percentage of a plausibility constraint.
        LogicalExpression: The condition.
    """

    class KindEnum(StrEnum):
        MandC = "MandC"
        LowPercC = "LowPercC"
        HighPercC = "HighPercC"

    Kind: KindEnum | None = attribute()
    Percentage: float | None = attribute()
    LogicalExpression: Expression | None = structure()


@dataclass(kw_only=True)
class ExistenceDef(CoreObject, kind=ClassKind.STRUCTURE, versions=ILI2C_ADDITIONS):
    """
    Where the value of an existence constraint has to exist (`REQUIRED IN`), ili2c's
    structure.

    Attributes:
        ExistsIn: The class.
        Attr: The attribute of the class.
    """

    ExistsIn: ElementRef = reference(target="Class", external=True, mandatory=True)
    Attr: PathOrInspFactor = structure(mandatory=True)


@dataclass(kw_only=True)
class ExistenceConstraint(Constraint, kind=ClassKind.CLASS):
    """
    An EXISTENCE CONSTRAINT.

    Attributes:
        Attr: The attribute whose value has to exist.
        RequiredIn: Where it has to exist, ili2c's addition.
    """

    Attr: PathOrInspFactor = structure(mandatory=True)
    RequiredIn: list[ExistenceDef] = structure(
        collection=Collection.BAG, mandatory=True, versions=ILI2C_ADDITIONS
    )


@dataclass(kw_only=True)
class ExistenceDefAssociation(
    CoreObject, kind=ClassKind.ASSOCIATION, name="ExistenceDef", versions=PUBLISHED_ONLY
):
    """
    The classes the value of an existence constraint has to exist in (`REQUIRED IN`), the
    association of the published model (2.4). ili2c replaces it by the structure
    ExistenceDef, which also holds the attribute of each class.

    Attributes:
        ExistenceConstraint: The existence constraint.
        ExistsIn: The class.
    """

    ExistenceConstraint: ElementRef = role(
        target="ExistenceConstraint", strongness=Strongness.COMPOSITION
    )
    ExistsIn: ElementRef = role(target="Class")


@dataclass(kw_only=True)
class UniqueConstraint(Constraint, kind=ClassKind.CLASS):
    """
    A UNIQUE constraint.

    Attributes:
        Where: The WHERE condition.
        Kind: Global, per basket (2.4) or LOCAL.
        UniqueDef: The attributes unique together.
    """

    class KindEnum(StrEnum):
        GlobalU = "GlobalU"
        BasketU = "BasketU"
        LocalU = "LocalU"

    Where: list[Expression] = structure(collection=Collection.BAG, maximum=1)
    Kind: KindEnum = attribute(mandatory=True)
    UniqueDef: list[PathOrInspFactor] = structure(collection=Collection.LIST, mandatory=True)


@dataclass(kw_only=True)
class SetConstraint(Constraint, kind=ClassKind.CLASS):
    """
    A SET CONSTRAINT.

    Attributes:
        Where: The WHERE condition.
        PerBasket: If it is checked per basket (2.4, `SET CONSTRAINT (BASKET)`), ili2c's
            addition.
        Constraint: The condition.
    """

    Where: list[Expression] = structure(collection=Collection.BAG, maximum=1)
    PerBasket: bool | None = attribute(versions=ILI2C_ADDITIONS)
    Constraint: Expression | None = structure()
