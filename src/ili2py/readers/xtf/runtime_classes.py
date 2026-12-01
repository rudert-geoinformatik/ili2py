"""
Creates the python classes of the specs (`specs`) at runtime, in one flat module. The runtime
library (`readers.xtf.runtime`) decides what is built when and where it is registered, the
factory only knows how a spec becomes a class: a dataclass, an enumeration or a plain class,
with the names of the flat layout written into the expressions of the spec.
"""

import copy
import re
import types
from abc import ABC
from collections.abc import Callable, Iterator
from dataclasses import make_dataclass
from enum import Enum
from types import ModuleType
from typing import Any, Union

from ili2py.readers.xtf.dataclass_access import (
    ArcAccess,
    AxesAccess,
    CoordDataclassAccess,
    MultiPolylineDataclassAccess,
    MultiSurfaceDataclassAccess,
    PolylineDataclassAccess,
    RingDataclassAccess,
    SegmentAccess,
    SurfaceDataclassAccess,
)
from ili2py.readers.xtf.specs import ClassSpec, FieldSpec, KeyExpression, PropertySpec


class RuntimeClassFactory:
    """
    Creates the classes of the specs in the flat module, the classes a spec depends on have to
    be in the module already.

    Attributes:
        module: The module the classes are created in, the expressions are evaluated there.
        names: The flat class names, key is the key of the class.
    """

    ACCESS: dict[str, type] = {
        "axes": AxesAccess,
        "arc": ArcAccess,
        "coord": CoordDataclassAccess,
        "segment": SegmentAccess,
        "polyline": PolylineDataclassAccess,
        "ring": RingDataclassAccess,
        "surface": SurfaceDataclassAccess,
        "multi_polyline": MultiPolylineDataclassAccess,
        "multi_surface": MultiSurfaceDataclassAccess,
    }

    # what the rendered modules import and the annotations of the specs use
    MODULE_NAMES: dict[str, Any] = {
        "Any": Any,
        "Union": Union,
        "Iterator": Iterator,
        "Enum": Enum,
        "ABC": ABC,
    }

    def __init__(self, module: ModuleType, names: dict[str, str]):
        """
        Args:
            module: The module the classes are created in.
            names: The flat class names, key is the key of the class (`flat_names`).
        """
        self.module = module
        self.names = names

    @staticmethod
    def slug(key: str) -> str:
        """
        Derives the class name of a key.

        Args:
            key: The key, e.g. 'oereb.GeometryCHLV95_V1.Line.Segment'.

        Returns:
            A valid python name, e.g. 'oereb_GeometryCHLV95_V1_Line_Segment'.
        """
        name = re.sub(r"\W", "_", key)
        return f"_{name}" if name[0].isdigit() else name

    @classmethod
    def flat_names(cls, specs: dict[str, ClassSpec]) -> dict[str, str]:
        """
        The class names in the flat module, the slug of the key. Two keys with the same slug
        (`a_b.c` and `a.b_c`) get a number, in the order of the specs.
        """
        names: dict[str, str] = {}
        used: set[str] = set()
        for key in specs:
            name = cls.slug(key)
            candidate, number = name, 1
            while candidate in used:
                number += 1
                candidate = f"{name}_{number}"
            used.add(candidate)
            names[key] = candidate
        return names

    @property
    def module_name(self) -> str:
        """The name of the module, every class claims to live there."""
        return self.module.__name__

    # the flat layout

    def annotate(self, expression: str) -> str:
        """The expression of a spec with the flat class names."""
        return KeyExpression.fill(expression, lambda key: self.names[key])

    def evaluate(self, expression: str) -> Any:
        """The object an expression of a spec stands for, in the flat module."""
        return eval(self.annotate(expression), self.module.__dict__)  # nosec B307

    # creating

    def create(self, spec: ClassSpec) -> type:
        """
        Creates the class of a spec: a dataclass, an enumeration or a plain class.

        Args:
            spec: The spec.

        Returns:
            The class, not registered yet.
        """
        name = self.names[spec.key]
        namespace: dict[str, Any] = {"__module__": self.module_name, "__qualname__": name}
        namespace |= spec.class_variables
        # the spec stays reachable, e.g. to render the class; INTERLIS names start with a
        # letter, so the name collides with no attribute
        namespace["__ili2py_spec__"] = spec
        if spec.doc is not None:
            namespace["__doc__"] = spec.doc
        if spec.meta is not None:
            meta_namespace = {"__module__": self.module_name, "__qualname__": f"{name}.Meta"}
            namespace["Meta"] = type("Meta", (), meta_namespace | spec.meta)
        for property_spec in spec.properties:
            namespace[property_spec.name] = self.build_property(property_spec)
        bases = tuple(self.evaluate(base) for base in spec.bases)
        if spec.access:
            # the access is written into the body of the rendered class, so it goes first
            bases = (self.ACCESS[spec.access], *bases)
        if spec.kind == "enum":
            return self.create_enum(spec, name, bases, namespace)
        if spec.kind == "class":
            return types.new_class(name, bases, exec_body=lambda body: body.update(namespace))
        return make_dataclass(
            name,
            self.dataclass_fields(spec.fields),
            bases=bases,
            namespace=namespace,
            module=self.module_name,
        )

    def dataclass_fields(self, fields: list[FieldSpec]) -> list[tuple[str, str, Any]]:
        """
        The fields as `make_dataclass` takes them. `make_dataclass` refuses a name twice,
        a class body does not mind. So a name defined twice keeps its position and gets the
        last definition, as in a class body (e.g. an attribute named like the TID field).

        Args:
            fields: The fields of the spec.

        Returns:
            Name, annotation and field of each one.
        """
        unique_fields: dict[str, FieldSpec] = {}
        for field_spec in fields:
            unique_fields[field_spec.name] = field_spec
        return [
            field_spec.build(self.annotate, self.evaluate)
            for field_spec in unique_fields.values()
        ]

    def create_enum(
        self, spec: ClassSpec, name: str, bases: tuple, namespace: dict[str, Any]
    ) -> type:
        """An enumeration as `enum.jinja2` of `writers.py.templates` renders it."""

        def body(enum_body: Any) -> None:
            for member in spec.members:
                enum_body[member.name] = (member.value, member.translations)
            enum_body["__new__"] = self.new_member
            for item, value in namespace.items():
                enum_body[item] = value

        return types.new_class(name, bases, exec_body=body)

    @staticmethod
    def new_member(cls: type, value: str, translations: dict[str, str]) -> Any:
        """
        The `__new__` of the enumerations. The value stays the plain XTF value, so xsdata
        finds the member by it, the translations are attached to each member.
        """
        member: Any = str.__new__(cls, value)
        member._value_ = value
        member.translations = translations
        return member

    @staticmethod
    def build_property(spec: PropertySpec) -> property:
        """
        The property of a spec. The rendered class writes the value as literal, so every
        call gives a fresh copy here as well.
        """
        fget: Callable[[Any], Any]
        if spec.attributes is not None:
            attributes = list(spec.attributes)

            def fget(obj: Any) -> Any:
                return [(attribute, getattr(obj, attribute)) for attribute in attributes]

        else:
            value = spec.value

            def fget(obj: Any) -> Any:
                return copy.deepcopy(value)

        return property(fget, doc=spec.doc)
