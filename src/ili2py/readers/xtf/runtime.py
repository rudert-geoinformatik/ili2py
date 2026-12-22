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
key, so it is unique in the flat module. How a spec becomes a class is the business of
`runtime_classes.RuntimeClassFactory`.
"""

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from io import TextIOBase
from pathlib import Path
from types import ModuleType
from typing import IO, Any, Self

from xsdata.formats.converter import Converter

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.readers.xtf.backend import XtfBackend
from ili2py.readers.xtf.converters import registered_types
from ili2py.readers.xtf.runtime_classes import RuntimeClassFactory
from ili2py.readers.xtf.spec_builder import SpecBuilder
from ili2py.readers.xtf.specs import ClassSpec
from ili2py.readers.xtf.xsdata_backend import XsdataBackend
from ili2py.writers.py.python_structure import Library
from ili2py.writers.py.render import prepare_library, spec_builders
from ili2py.writers.py.spec_renderer import SpecRenderer

PREFIX = "ili2py"


class RuntimeClasses:
    """
    Classes built at runtime from specs, flat in one module. Where the specs come from is the
    business of the subclass or of the caller, e.g. the models of an IMD (`RuntimeLibrary`) or
    the core classes of IlisMeta16 (`formats.interlis.interlis_24.ilismeta16.imd`).

    The classes are registered in a module (`sys.modules`) while they are built, so the
    annotations can be resolved. The module offers the converters of the special types and the
    enumerations as `registered_converters`, so a backend reads the runtime classes as it reads
    the rendered ones:

        XsdataBackend(compact_geometry=True).read("data.xtf", library.transfer)

    Attributes:
        name: The name of the classes, the first part of the keys.
        specs: The specs of the classes, key is the python path in the rendered library.
        transfer_key: The key of the class of the root element of the XTF.
        special_types: The keys of the domain types needing a converter.
        names: The flat class names, key is the key of the class.
        classes: The registry, key is the python path in the rendered library.
        module_name: The name of the module the classes are registered in.
        module: The module the classes are registered in.
        factory: Creates the classes in the module.
    """

    def __init__(
        self,
        name: str,
        specs: list[ClassSpec],
        transfer_key: str,
        special_types: list[str] | None = None,
    ):
        """
        Args:
            name: The name of the classes, the first part of the keys.
            specs: The specs of the classes.
            transfer_key: The key of the class of the root element of the XTF.
            special_types: The keys of the domain types needing a converter.
        """
        self.name = name
        self.specs: dict[str, ClassSpec] = {spec.key: spec for spec in specs}
        self.transfer_key = transfer_key
        self.special_types = special_types or []
        self.names = RuntimeClassFactory.flat_names(self.specs)
        self.module_name = f"{PREFIX}_runtime_{RuntimeClassFactory.slug(name)}"
        self.reset()
        self._building: set[str] = set()

    @property
    def is_built(self) -> bool:
        """If there is a class for every spec."""
        return len(self.classes) == len(self.specs)

    @property
    def transfer(self) -> type:
        """The class of the root element of the XTF, the library is built if needed."""
        self.build()
        return self.classes[self.transfer_key]

    @property
    def bin_bl_box(self) -> type | None:
        """The bytes type of BLACKBOX BINARY, it needs a converter. None without BLACKBOX."""
        return None

    def __enter__(self) -> Self:
        return self.build()

    def __exit__(self, *args: Any) -> None:
        self.unload()

    def build(self) -> Self:
        """
        Builds all classes and registers the module of the classes in `sys.modules`. Nothing
        happens if the classes are built and registered already, classes which were unloaded
        are registered again.

        Returns:
            The classes themselves.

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
            self.reset()
            raise
        return self

    def unload(self) -> None:
        """Removes the module of the classes from `sys.modules`."""
        if sys.modules.get(self.module_name) is self.module:
            del sys.modules[self.module_name]

    def new_module(self) -> ModuleType:
        """The empty module of the classes, with what the annotations and backends need."""
        module = ModuleType(self.module_name)
        module.__dict__.update(RuntimeClassFactory.MODULE_NAMES)
        module.registered_converters = self.registered_converters  # type: ignore[attr-defined]
        return module

    def reset(self) -> None:
        """Forgets the classes built so far, the next build starts in a fresh module."""
        self.classes: dict[str, type] = {}
        self.module = self.new_module()
        self.factory = RuntimeClassFactory(self.module, self.names)

    @contextmanager
    def registered_converters(
        self, converters: dict[type, Converter] | None = None
    ) -> Iterator[None]:
        """
        Registers BLACKBOX BINARY (if any), the special types of the domains and the
        enumerations as xsdata converters, see `converters.registered_types`.

        Args:
            converters: Further converters, key is the type.
        """
        special_types = [self.classes[key] for key in self.special_types]
        enumerations = [
            self.classes[key] for key, spec in self.specs.items() if spec.kind == "enum"
        ]
        with registered_types(self.bin_bl_box, special_types, converters, enumerations):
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

    def objects(
        self, source: str | Path | IO[bytes], backend: XsdataBackend | None = None
    ) -> Iterator[tuple[Any, Any]]:
        """
        Parses an XTF into objects of the runtime classes one by one, without the tree of the
        whole transfer, the library is built if needed.

        Args:
            source: The path or file object of the XTF.
            backend: The backend reading the XTF, `XsdataBackend` with its defaults if None.

        Yields:
            The basket, without its objects, and the object.
        """
        return (backend or XsdataBackend()).objects(source, self.transfer)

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
            created = self.factory.create(spec)
        finally:
            self._building.discard(key)
        setattr(self.module, created.__name__, created)
        self.classes[key] = created
        return created


class RuntimeLibrary(RuntimeClasses):
    """
    The classes to read and write the XTF of the models of an IMD, built at runtime.

    Usage:
        with RuntimeLibrary.from_imd("Model.imd", "model") as library:
            transfer = library.read("data.xtf")
            library.classes["model.Model.Topic.Class"]

    Attributes:
        library: The library structure of the generator, prepared for the INTERLIS version.
        builder: The builder of the specs of the INTERLIS version of the models.
        oids: The key of the class an INTERLIS element is built as, key is the tid.
    """

    def __init__(self, library: Library, index: Index):
        """
        Args:
            library: The library structure of the generator (`Library.from_imd`), its name is
                the first part of the keys.
            index: The index of the IMD.
        """
        # the tags of translated models are in the translated language in INTERLIS 2.3
        self.library, builder_class = prepare_library(library, index)
        self.builder = builder_class(self.library)
        specs = self.builder.build()
        special_types = [key for keys in self.builder.special_types.values() for key in keys]
        super().__init__(self.library.name, specs, self.builder.transfer, special_types)
        self.oids = {spec.oid: spec.key for spec in self.specs.values() if spec.oid}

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
            metamodel.datasection.ModelData,
            index,
            name or RuntimeClassFactory.slug(index.root_model),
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
        for builder_class in spec_builders.values():
            if builder_class.builds(ili_version):
                return builder_class
        raise ValueError(f"ili version '{ili_version}' not supported")

    @property
    def ili_version(self) -> str:
        """The INTERLIS version of the models (2.3 or 2.4)."""
        return self.builder.ili_version

    @property
    def bin_bl_box(self) -> type:
        """The bytes type of BLACKBOX BINARY, it needs a converter."""
        self.build()
        return self.classes[self.builder.bin_bl_box]

    def class_of_oid(self, oid: str) -> type:
        """The class an INTERLIS element (class, structure, domain, ...) is built as."""
        self.build()
        return self.classes[self.oids[oid]]

    def render(self, built_class: type) -> str:
        """
        The source of a runtime class as the rendered library has it, made of the spec the
        class is built of (`__ili2py_spec__`), with the classes nested in it.

        Args:
            built_class: A class of this library.

        Returns:
            The source of the class, names as the module of the rendered library sees them.
        """
        spec = built_class.__ili2py_spec__  # type: ignore[attr-defined]
        renderer = SpecRenderer(self.name, list(self.specs.values()), self.builder.modules)
        names = renderer.layout.names_in(renderer.layout.module_of(spec.key))
        return renderer.render_class(spec, names)
