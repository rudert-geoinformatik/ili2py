"""
Builds the class specs (`specs`) of a library from the structure the generator prepares
(`writers.py.python_structure`). The specs are what the templates of `writers.py` render: the
same classes, fields, docstrings, properties and enumeration members, only the layout of
packages, modules and nested classes is left to whoever uses the specs.

`SpecBuilder` holds what both transfer versions share, each version subclasses it and only
tells where its XTF differs (`readers.interlis_23.xtf.spec_builder`,
`readers.interlis_24.xtf.spec_builder`), as the geometry tags do it
(`interfaces.interlis.GeometryTags`). The parts of the rendered files are built by the
builders it stacks on, see `spec_base`.
"""

from abc import abstractmethod

from ili2py.readers.xtf.spec_base import Place, Scope
from ili2py.readers.xtf.spec_definitions import DefinitionSpecBuilder
from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec, PropertySpec
from ili2py.writers.py.python_structure import Choice, Module


class SpecBuilder(DefinitionSpecBuilder):
    """
    Builds the specs of all classes of a library, in the order of the rendered files.

    Usage:
        specs = Ili23SpecBuilder(library).build()
    """

    @property
    def bin_bl_box(self) -> str:
        """The key of the class holding the bytes of BLACKBOX BINARY, it needs a converter."""
        return f"{self.name}.references.{self.bin_bl_box_name}"

    @property
    def transfer(self) -> str:
        """The key of the class of the root element of the XTF."""
        return f"{self.name}.xtf_opening.Transfer"

    def build(self) -> list[ClassSpec]:
        """
        Builds the specs of the references, the transfer and all packages and modules, then
        replaces the names by keys.

        Returns:
            The specs.
        """
        self.declare_module(self.name, package=True, doc=self.docstring(self.library.doc))
        self.references()
        self.xtf_opening()
        for package in self.library.packages:
            package_key = f"{self.name}.{package.name}"
            self.declare_module(
                package_key,
                package=True,
                doc=self.docstring(package.doc),
                variables={
                    "VERSION": package.version,
                    "ILI_VERSION": package.ili_version,
                    "metadata": self.module_metadata(package),
                },
            )
            scope = self.module_scope(package, with_interlis=package.name != "INTERLIS")
            self.all_definitions(package, Place.module_level(package_key, scope), package.name)
            for module in package.modules:
                module_scope = self.module_scope(module, with_interlis=True)
                self.declare_module(
                    f"{package_key}.{module.name}",
                    doc=self.docstring(module.doc),
                    variables={"metadata": self.module_metadata(module)},
                )
                place = Place.module_level(f"{package_key}.{module.name}", module_scope)
                self.all_definitions(module, place, package.name)
                self.basket(module, place)
            for definition in package.type_definitions:
                if definition["kind"] in self.special_types:
                    self.special_types[definition["kind"]].append(
                        f"{package_key}.{definition['name']}"
                    )
        self.resolve_names()
        return list(self.specs.values())

    # where the XTF of the transfer versions differs

    @abstractmethod
    def choice(self, item: Choice) -> ChoiceSpec:
        """The choice of a basket element or of a basket in the data section."""

    @abstractmethod
    def reference_classes(self, place: Place) -> None:
        """The classes of `references` holding references, OIDs and BLACKBOX BINARY."""

    @abstractmethod
    def model_fields(self) -> list[FieldSpec]:
        """The fields of a model of the header section."""

    def header_classes(self, place: Place) -> None:
        """The classes the header section needs, declared before it. None by default."""

    @abstractmethod
    def header(self, header: ClassSpec, place: Place) -> None:
        """The fields of the header section after the models, with the classes they need."""

    @abstractmethod
    def basket_name(self, module: Module) -> str:
        """The XML name of the basket of a topic."""

    @abstractmethod
    def basket_attributes(self) -> list[FieldSpec]:
        """The XML attributes of a basket."""

    # the module references

    def references(self) -> None:
        """
        The module `references`, the classes every rendered module imports: references, OIDs
        and the BLACKBOX types.
        """
        scope = Scope()
        place = Place.module_level(self.declare_module(f"{self.name}.references").key, scope)
        self.reference_classes(place)
        self.declare("XmlBlBoxType", place, kind="class", bases=["str"])

    # the module xtf_opening

    def transfer_metadata(self, name: str) -> PropertySpec:
        """
        The `metadata` of a transfer element. It stands for no INTERLIS element, so it is
        named by its XML name.
        """
        return self.metadata_property(
            oid=self.transfer_name(name), kind=None, meta_attributes={}, translations={}
        )

    def xtf_opening(self) -> None:
        """
        The module `xtf_opening`: the transfer with its header and data section, the entry
        point of reading. The data section offers the baskets of all topics as choices.
        """
        scope = Scope()
        self.import_classes(scope, self.library.related_class_imports)
        place = Place.module_level(self.declare_module(f"{self.name}.xtf_opening").key, scope)
        namespace = self.ili_namespace

        topic_choices = self.library.topic_choices
        data_section, _ = self.declare("DataSection", place, meta={"namespace": namespace})
        annotation = " | ".join(item.type_reference for item in topic_choices)
        data_section.fields = [
            FieldSpec.elements(
                "baskets", f"list[{annotation}]", [self.choice(item) for item in topic_choices]
            )
        ]
        data_section.properties = [self.transfer_metadata("datasection")]

        model, _ = self.declare("Model", place, meta={"namespace": namespace})
        model.fields = self.model_fields()
        model.properties = [self.transfer_metadata("model")]
        models, _ = self.declare("ModelsType", place)
        models.fields = [
            FieldSpec.elements(
                "choice",
                "list[Model]",
                [ChoiceSpec(self.transfer_name("model"), "Model", namespace)],
            )
        ]

        self.header_classes(place)
        header, _ = self.declare("HeaderSection", place, meta={"namespace": namespace})
        header.fields = [
            FieldSpec.element(
                "models", self.transfer_name("models"), "ModelsType", namespace, required=True
            )
        ]
        self.header(header, place)
        header.properties = [self.transfer_metadata("headersection")]

        transfer, _ = self.declare(
            "Transfer",
            place,
            meta={"namespace": namespace, "name": self.transfer_name("transfer")},
        )
        transfer.fields = [
            FieldSpec.element(
                name, self.element_tag(name), annotation, namespace, required=True
            )
            for name, annotation in [
                ("headersection", "HeaderSection"),
                ("datasection", "DataSection"),
            ]
        ]
        transfer.properties = [self.transfer_metadata("transfer")]

    def basket(self, module: Module, place: Place) -> None:
        """The basket class of a topic (`<Topic>TOPIC`), only if elements are allowed in it."""
        if not (module.basket and module.basket.choices):
            return
        items = module.basket.choices
        basket, _ = self.declare(
            f"{module.name}TOPIC", place, meta={"name": self.basket_name(module)}
        )
        annotation = ", ".join(item.type_reference for item in items)
        basket.fields = [
            FieldSpec.elements(
                "elements",
                f"list[Union[{annotation}]]",
                [self.choice(item) for item in items],
            ),
            *self.basket_attributes(),
        ]
        # the topic is known by its INTERLIS name, as a class is
        basket.properties = [
            self.metadata_property(
                oid=module.identifier,
                kind="SubModel",
                meta_attributes=self.meta_attributes(module.meta_attributes),
                translations=module.translations,
            )
        ]
