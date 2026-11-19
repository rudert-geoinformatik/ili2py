"""
Builds the python classes to read and write XTF at runtime, without rendering any code. The
classes are the ones of the rendered library (see `writers.py.render`), built from the same
specs (`spec_builder`): same fields, XML names, docstrings, properties, enumerations, domain
types and geometry classes.

Only the layout differs. The rendered library spreads the classes over packages and modules
and nests helper classes in the class body, the runtime keeps all of them flat in one module.
A class is found by its key, the python path it has in the rendered library: what the rendered
library offers as `from oereb.GeometryCHLV95_V1 import Line` is
`library.classes["oereb.GeometryCHLV95_V1.Line"]` at runtime, `Line.Segment` is
`library.classes["oereb.GeometryCHLV95_V1.Line.Segment"]`. The class name is the slug of the
key, so the objects can be pickled.
"""

import copy
import re
import sys
import types
from abc import ABC
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import make_dataclass
from enum import Enum
from io import TextIOBase
from pathlib import Path
from types import ModuleType
from typing import IO, Any, Union

from xsdata.formats.converter import Converter

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_23.xtf.spec_builder import Ili23SpecBuilder
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.readers.interlis_24.xtf.spec_builder import Ili24SpecBuilder
from ili2py.readers.xtf.backend import XtfBackend
from ili2py.readers.xtf.converters import registered_types
from ili2py.readers.xtf.dataclass_access import (
    ArcAccess,
    AxesAccess,
    CoordDataclassAccess,
    MultiPolylineDataclassAccess,
    MultiSurfaceDataclassAccess,
    PolylineDataclassAccess,
    SegmentAccess,
    SurfaceDataclassAccess,
)
from ili2py.readers.xtf.spec_builder import SpecBuilder
from ili2py.readers.xtf.specs import ClassSpec, FieldSpec, PropertySpec, fill_keys
from ili2py.readers.xtf.xsdata_backend import XsdataBackend
from ili2py.writers.helpers import handle_model_versions
from ili2py.writers.py.python_structure import Library
from ili2py.writers.py.render import prepare_library

PREFIX = "ili2py"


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


class RuntimeLibrary:
    """
    The classes to read and write the XTF of the models of an IMD, built at runtime.

    Usage:
        with RuntimeLibrary.from_imd("Model.imd", "model") as library:
            transfer = library.read("data.xtf")
            library.classes["model.Model.Topic.Class"]

    The classes are registered in a module (`sys.modules`) while the library is built, so the
    annotations can be resolved and the objects can be pickled. The module offers the
    converters of the special types as `registered_converters`, so a backend reads the
    runtime classes as it reads the rendered ones:

        XsdataBackend(compact_geometry=True).read("data.xtf", library.transfer)

    Attributes:
        library: The library structure of the generator, prepared for the INTERLIS version.
        builder: The builder of the specs of the INTERLIS version of the models.
        specs: The specs of the classes, key is the python path in the rendered library.
        special_types: The keys of the domain types needing a converter.
        names: The flat class names, key is the key of the class.
        classes: The registry, key is the python path in the rendered library.
        oids: The key of the class an INTERLIS element is built as, key is the tid.
        module_name: The name of the module the classes are registered in.
        module: The module the classes are registered in.
    """

    ACCESS: dict[str, type] = {
        "axes": AxesAccess,
        "arc": ArcAccess,
        "coord": CoordDataclassAccess,
        "segment": SegmentAccess,
        "polyline": PolylineDataclassAccess,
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

    def __init__(self, library: Library, index: Index):
        """
        Args:
            library: The library structure of the generator (`Library.from_imd`), its name is
                the first part of the keys.
            index: The index of the IMD.
        """
        # the tags of translated models are in the translated language in INTERLIS 2.3
        self.library, _ = prepare_library(library, index)
        self.builder = self.spec_builder(handle_model_versions(index))(self.library)
        self.specs: dict[str, ClassSpec] = {spec.key: spec for spec in self.builder.build()}
        self.special_types = [
            key for keys in self.builder.special_types.values() for key in keys
        ]
        self.names = self.flat_names(self.specs)
        self.oids = {spec.oid: spec.key for spec in self.specs.values() if spec.oid}
        self.module_name = f"{PREFIX}_runtime_{slug(self.library.name)}"
        self.classes: dict[str, type] = {}
        self.module = self.new_module()
        self._building: set[str] = set()

    @classmethod
    def from_imd(cls, imd_path: str | Path, name: str | None = None) -> "RuntimeLibrary":
        """
        Reads the IMD and prepares the runtime library, call `build` (or use it as context
        manager) to create the classes.

        Args:
            imd_path: The path of the IMD.
            name: The name of the library, the first part of the keys. The root model if
                None.

        Returns:
            The runtime library.
        """
        metamodel = Imd16Reader().read(str(imd_path))
        index = Index(metamodel.datasection)
        library = Library.from_imd(
            metamodel.datasection.ModelData, index, name or slug(index.root_model)
        )
        return cls(library, index)

    @staticmethod
    def spec_builder(ili_version: str) -> type[SpecBuilder]:
        """
        The builder of the specs of an INTERLIS version. The runtime only chooses, what the
        classes of a version look like is the business of the builders.

        Args:
            ili_version: The INTERLIS version of the models.

        Returns:
            The builder class.

        Raises:
            ValueError: If no builder builds the version.
        """
        for builder_class in (Ili23SpecBuilder, Ili24SpecBuilder):
            if builder_class.builds(ili_version):
                return builder_class
        raise ValueError(f"ili version '{ili_version}' not supported")

    @staticmethod
    def flat_names(specs: dict[str, ClassSpec]) -> dict[str, str]:
        """
        The class names in the flat module, the slug of the key. Two keys with the same slug
        (`a_b.c` and `a.b_c`) get a number, in the order of the specs.
        """
        names: dict[str, str] = {}
        used: set[str] = set()
        for key in specs:
            name = slug(key)
            candidate, number = name, 1
            while candidate in used:
                number += 1
                candidate = f"{name}_{number}"
            used.add(candidate)
            names[key] = candidate
        return names

    @property
    def name(self) -> str:
        """The name of the library, the first part of the keys."""
        return self.library.name

    @property
    def ili_version(self) -> str:
        """The INTERLIS version of the models (2.3 or 2.4)."""
        return self.builder.ili_version

    @property
    def is_built(self) -> bool:
        return len(self.classes) == len(self.specs)

    @property
    def transfer(self) -> type:
        """The class of the root element of the XTF, the library is built if needed."""
        self.build()
        return self.classes[self.builder.transfer]

    @property
    def bin_bl_box(self) -> type:
        """The bytes type of BLACKBOX BINARY, it needs a converter."""
        self.build()
        return self.classes[self.builder.bin_bl_box]

    def class_of_oid(self, oid: str) -> type:
        """The class an INTERLIS element (class, structure, domain, ...) is built as."""
        self.build()
        return self.classes[self.oids[oid]]

    def __enter__(self) -> "RuntimeLibrary":
        return self.build()

    def __exit__(self, *args: Any) -> None:
        self.unload()

    def build(self) -> "RuntimeLibrary":
        """
        Builds all classes and registers the module of the classes in `sys.modules`. Nothing
        happens if the library is built and registered already, a library which was unloaded
        is registered again.

        Returns:
            The library itself.

        Raises:
            ImportError: If a module with the name is imported already.
        """
        if sys.modules.get(self.module_name) is self.module:
            return self
        if self.module_name in sys.modules:
            raise ImportError(f"a module named '{self.module_name}' is imported already")
        sys.modules[self.module_name] = self.module
        if self.is_built:
            return self
        try:
            for key in self.specs:
                self.ensure(key)
        except Exception:
            self.unload()
            self.classes = {}
            self.module = self.new_module()
            raise
        return self

    def unload(self) -> None:
        """Removes the module of the classes from `sys.modules`."""
        if sys.modules.get(self.module_name) is self.module:
            del sys.modules[self.module_name]

    def new_module(self) -> ModuleType:
        """The empty module of the classes, with what the annotations and backends need."""
        module = ModuleType(self.module_name)
        module.__dict__.update(self.MODULE_NAMES)
        module.registered_converters = self.registered_converters  # type: ignore[attr-defined]
        return module

    @contextmanager
    def registered_converters(
        self, converters: dict[type, Converter] | None = None
    ) -> Iterator[None]:
        """
        Registers BLACKBOX BINARY and the special types of the domains as xsdata converters,
        see `converters.registered_types`.

        Args:
            converters: Further converters, key is the type.
        """
        special_types = [self.classes[key] for key in self.special_types]
        with registered_types(self.bin_bl_box, special_types, converters):
            yield

    def read(self, source: str | Path | IO[bytes], backend: XtfBackend | None = None) -> Any:
        """
        Parses an XTF into objects of the runtime classes, the library is built if needed.

        Args:
            source: The path or file object of the XTF.
            backend: The backend reading the XTF, `XsdataBackend` with its defaults if None.

        Returns:
            The transfer object tree.
        """
        return (backend or XsdataBackend()).read(source, self.transfer)

    def write(
        self,
        transfer: Any,
        out: TextIOBase,
        ns_map: dict[str | None, str] | None = None,
        backend: XtfBackend | None = None,
    ) -> None:
        """
        Serializes a transfer object tree of the runtime classes to an XTF.

        Args:
            transfer: The transfer object tree.
            out: The text stream to write to.
            ns_map: The namespace prefixes, key None is the default namespace.
            backend: The backend writing the XTF, `XsdataBackend` with its defaults if None.
        """
        self.build()
        (backend or XsdataBackend()).write(transfer, out, ns_map)

    # the flat layout

    def annotate(self, expression: str) -> str:
        """The expression of a spec with the flat class names."""
        return fill_keys(expression, lambda key: self.names[key])

    def evaluate(self, expression: str) -> Any:
        """The object an expression of a spec stands for, in the flat module."""
        return eval(self.annotate(expression), self.module.__dict__)  # nosec B307

    # building

    def ensure(self, key: str) -> type:
        """
        Builds the class of a key if it does not exist yet, the classes it depends on first
        (bases and choices, see `ClassSpec.dependencies`).

        Args:
            key: The key of the class.

        Returns:
            The class.

        Raises:
            RecursionError: If a class depends on itself.
        """
        if key in self.classes:
            return self.classes[key]
        if key in self._building:
            raise RecursionError(f"{key} depends on itself")
        self._building.add(key)
        try:
            spec = self.specs[key]
            for dependency in spec.dependencies():
                if dependency in self.specs:
                    self.ensure(dependency)
            created = self.create(spec)
        finally:
            self._building.discard(key)
        setattr(self.module, created.__name__, created)
        self.classes[key] = created
        return created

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
        # a name defined twice keeps its position and gets the last definition, as in a class
        # body (e.g. an attribute named like the TID field)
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
        """An enumeration as `definitions/enumerations.jinja2` renders it."""

        def body(enum_body: Any) -> None:
            for member in spec.members:
                enum_body[member.name] = (member.value, member.translations)
            enum_body["__new__"] = self.new_member
            for item, value in namespace.items():
                enum_body[item] = value

        return types.new_class(name, bases, exec_body=body)

    @staticmethod
    def new_member(cls: type, value: str, translations: dict[str, str]) -> Any:
        # the value stays the plain XTF value, translations are attached to each member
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
