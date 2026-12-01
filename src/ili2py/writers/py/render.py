import copy
import os
import shutil
from pathlib import Path

import autoflake
import black
import isort

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_23.xtf.spec_builder import Ili23SpecBuilder
from ili2py.readers.interlis_24.xtf.spec_builder import Ili24SpecBuilder
from ili2py.readers.xtf.spec_builder import SpecBuilder
from ili2py.writers.helpers import handle_model_versions
from ili2py.writers.py.python_structure import Library
from ili2py.writers.py.spec_renderer import SpecRenderer
from ili2py.writers.py.transfer_names import translate_transfer_names

# the builders own what the classes of a version look like, namespaces included
spec_builders: dict[str, type[SpecBuilder]] = {
    "2.3": Ili23SpecBuilder,
    "2.4": Ili24SpecBuilder,
}


def prepare_library(library: Library, index: Index) -> tuple[Library, type[SpecBuilder]]:
    """
    Prepares the library for the INTERLIS version of the models. Used by the rendered and the
    runtime classes (`readers.xtf.runtime`), so both are derived from the same input.

    Args:
        library: The library of the IMD.
        index: The index of the IMD.

    Returns:
        The library to create the classes of and the builder of the specs of the version.

    Raises:
        NotImplementedError: If the INTERLIS version is neither 2.3 nor 2.4.
    """
    ili_version = handle_model_versions(index)
    if ili_version not in spec_builders:
        raise NotImplementedError(f"ili version '{ili_version}' not supported")
    if ili_version == "2.3":
        # the tags of translated models are in the translated language in INTERLIS 2.3 only,
        # the passed library stays the one of the original models
        library = copy.deepcopy(library)
        translate_transfer_names(library, index)
    return library, spec_builders[ili_version]


def create_python_classes(
    library: Library, index: Index, output_path: str, beautify: bool = True
):
    """
    Renders the python library of an IMD, what `ili2py python-classes` does. The specs come
    from the builder of the INTERLIS version, the very same the runtime classes are built of
    (`readers.xtf.runtime`).

    Args:
        library: The library of the IMD.
        index: The index of the IMD.
        output_path: The folder the library folder is written to.
        beautify: If the files are cleaned and formatted (autoflake, isort, black).
    """
    library, builder_class = prepare_library(library, index)
    reader_classes(builder_class(library), output_path, beautify=beautify)


def library_storage_name(library_name: str) -> str:
    """The folder of a library, the last part of its dotted name."""
    return library_name.split(".")[-1]


def reader_classes(builder: SpecBuilder, output_path: str, beautify: bool = True):
    """
    Renders the classes of the specs of a builder as python library.

    Args:
        builder: The builder of the specs, not built yet.
        output_path: The folder the library folder is written to.
        beautify: If the files are cleaned and formatted (autoflake, isort, black).
    """
    specs = builder.build()
    # we expect the name to contain dots (as python dotted path) this can be used to create the
    # interface in the correct way for a library where it should be included to. As we always
    # want the folder of the library package to be named after the library we expect the last
    # element the right match in any case.
    target_path = os.path.join(output_path, library_storage_name(builder.name))
    if os.path.isdir(target_path):
        shutil.rmtree(target_path)
    py_files = SpecRenderer(builder.name, specs, builder.modules, builder.special_types).write(
        output_path
    )
    if beautify:
        beautify_files(py_files)


def beautify_files(py_files: list[Path]):
    """
    Cleans and formats the rendered files one by one: autoflake takes the unused imports
    away, isort sorts the rest and black gives the shape. The templates write generously,
    these three tidy up behind them.

    Args:
        py_files: The files to beautify.
    """
    mode = black.FileMode(line_length=79)
    for file_path in py_files:
        code = file_path.read_text(encoding="utf-8")
        fixed_code = autoflake.fix_code(
            code,
            remove_all_unused_imports=True,
            remove_unused_variables=True,
        )
        file_path.write_text(fixed_code, encoding="utf-8")
        isort.file(file_path, profile="black", float_to_top=True, quiet=True)
        black.format_file_in_place(
            file_path, fast=False, mode=mode, write_back=black.WriteBack.YES
        )
