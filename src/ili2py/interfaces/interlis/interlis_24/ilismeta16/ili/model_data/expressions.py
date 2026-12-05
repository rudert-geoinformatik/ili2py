"""
IlisMeta16, TOPIC ModelData, the section

    /** Expressions, factors
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ILI2C_ADDITIONS,
    ClassKind,
    Collection,
    CoreObject,
    ElementRef,
    attribute,
    reference,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Expression


@dataclass(kw_only=True)
class UnaryExpr(Expression, kind=ClassKind.STRUCTURE):
    """
    An expression of one operand.

    Attributes:
        Operation: NOT or DEFINED, ili2c adds Nested (parentheses).
        SubExpression: The operand.
    """

    class OperationEnum(StrEnum):
        Not = "Not"
        Defined = "Defined"
        Nested = "Nested"

    Operation: OperationEnum | None = attribute(value_versions={"Nested": ILI2C_ADDITIONS})
    SubExpression: Expression | None = structure()


@dataclass(kw_only=True)
class CompoundExpr(Expression, kind=ClassKind.STRUCTURE):
    """
    An expression of several operands.

    Attributes:
        Operation: The operation, ili2c adds Add and Sub. A value of the sub enumeration is
            written with its path (`Relation.Equal`).
        SubExpressions: The operands.
    """

    class OperationEnum(StrEnum):
        Implication = "Implication"
        And = "And"
        Or = "Or"
        Mult = "Mult"
        Div = "Div"
        Add = "Add"
        Sub = "Sub"
        Relation_Equal = "Relation.Equal"
        Relation_NotEqual = "Relation.NotEqual"
        Relation_LessOrEqual = "Relation.LessOrEqual"
        Relation_GreaterOrEqual = "Relation.GreaterOrEqual"
        Relation_Less = "Relation.Less"
        Relation_Greater = "Relation.Greater"

    Operation: OperationEnum | None = attribute(
        value_versions={"Add": ILI2C_ADDITIONS, "Sub": ILI2C_ADDITIONS}
    )
    SubExpressions: list[Expression] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class Factor(Expression, kind=ClassKind.STRUCTURE, abstract=True):
    """A factor of an expression."""


@dataclass(kw_only=True)
class PathEl(CoreObject, kind=ClassKind.STRUCTURE):
    """
    An element of a path.

    Attributes:
        Kind: What the element is, ORDERED: from ReferenceAttr on it has a Ref.
        Ref: The meta element of the element.
        NumIndex: The index of a LIST element.
        SpecIndex: FIRST or LAST of a LIST.
    """

    class KindEnum(StrEnum):
        This = "This"
        ThisArea = "ThisArea"
        ThatArea = "ThatArea"
        Parent = "Parent"
        ReferenceAttr = "ReferenceAttr"
        AssocPath = "AssocPath"
        Role = "Role"
        ViewBase = "ViewBase"
        Attribute = "Attribute"
        MetaObject = "MetaObject"

    class SpecIndexEnum(StrEnum):
        First = "First"
        Last = "Last"

    Kind: KindEnum | None = attribute()
    Ref: ElementRef | None = reference(target="MetaElement", external=True)
    NumIndex: int | None = attribute()
    SpecIndex: SpecIndexEnum | None = attribute()


@dataclass(kw_only=True)
class PathOrInspFactor(Factor, kind=ClassKind.STRUCTURE):
    """
    A path or an inspection.

    Attributes:
        PathEls: The elements of the path.
        Inspection: The view of an inspection.
    """

    PathEls: list[PathEl] = structure(collection=Collection.LIST)
    Inspection: ElementRef | None = reference(target="View", external=True)


@dataclass(kw_only=True)
class EnumAssignment(CoreObject, kind=ClassKind.STRUCTURE):
    """
    A case of an enumeration mapping.

    Attributes:
        ValueToAssign: The value.
        MinEnumValue: The enumeration value, the first of a range.
        MaxEnumValue: The last enumeration value of a range.
    """

    ValueToAssign: Expression | None = structure()
    MinEnumValue: ElementRef = reference(target="EnumNode", external=True, mandatory=True)
    MaxEnumValue: ElementRef | None = reference(target="EnumNode", external=True)


@dataclass(kw_only=True)
class EnumMapping(Factor, kind=ClassKind.STRUCTURE):
    """
    An enumeration mapping (`WITH`) of a graphic.

    Attributes:
        EnumValue: The path to the enumeration.
        Cases: The cases.
    """

    EnumValue: PathOrInspFactor | None = structure()
    Cases: list[EnumAssignment] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class ClassRef(CoreObject, kind=ClassKind.STRUCTURE):
    """
    A reference to a class.

    Attributes:
        Ref: The class.
    """

    Ref: ElementRef = reference(target="Class", external=True, mandatory=True)


@dataclass(kw_only=True)
class ActualArgument(CoreObject, kind=ClassKind.STRUCTURE):
    """
    An actual argument of a function call.

    Attributes:
        FormalArgument: The formal argument.
        Kind: An expression or ALL OF classes.
        Expression: The expression, for the kind Expression.
        ObjectClasses: The classes, for the kind AllOf.
    """

    class KindEnum(StrEnum):
        Expression = "Expression"
        AllOf = "AllOf"

    FormalArgument: ElementRef = reference(target="Argument", external=True, mandatory=True)
    Kind: KindEnum = attribute(mandatory=True)
    Expression: "list[Expression]" = structure(collection=Collection.BAG, maximum=1)
    ObjectClasses: list[ClassRef] = structure(collection=Collection.BAG)


@dataclass(kw_only=True)
class FunctionCall(Factor, kind=ClassKind.STRUCTURE):
    """
    A function call.

    Attributes:
        Function: The function.
        Arguments: The actual arguments.
    """

    Function: ElementRef = reference(target="FunctionDef", external=True, mandatory=True)
    Arguments: list[ActualArgument] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class RuntimeParamRef(Factor, kind=ClassKind.STRUCTURE):
    """
    A runtime parameter.

    Attributes:
        RuntimeParam: The parameter.
    """

    RuntimeParam: ElementRef = reference(target="AttrOrParam", mandatory=True)


@dataclass(kw_only=True)
class Constant(Factor, kind=ClassKind.STRUCTURE):
    """
    A constant.

    Attributes:
        Value: The value as written in the model.
        Type: The type of the value.
    """

    class TypeEnum(StrEnum):
        Undefined = "Undefined"
        Numeric = "Numeric"
        Text = "Text"
        Enumeration = "Enumeration"

    Value: str = attribute(mandatory=True)
    Type: TypeEnum = attribute(mandatory=True)


@dataclass(kw_only=True)
class ClassConst(Factor, kind=ClassKind.STRUCTURE):
    """
    A class as constant.

    Attributes:
        Class: The class.
    """

    Class: ElementRef | None = reference(target="Class", external=True)


@dataclass(kw_only=True)
class AttributeConst(Factor, kind=ClassKind.STRUCTURE):
    """
    An attribute as constant.

    Attributes:
        Attribute: The attribute.
    """

    Attribute: ElementRef | None = reference(target="AttrOrParam", external=True)


@dataclass(kw_only=True)
class UnitRef(Factor, kind=ClassKind.STRUCTURE):
    """
    A unit in the definition of a unit.

    Attributes:
        Unit: The unit.
    """

    Unit: ElementRef | None = reference(target="Unit", external=True)


@dataclass(kw_only=True)
class UnitFunction(Factor, kind=ClassKind.STRUCTURE):
    """
    A function in the definition of a unit.

    Attributes:
        Explanation: The explanation.
    """

    Explanation: str = attribute(mandatory=True)
