"""
IlisMeta16, TOPIC ModelTranslation, the whole topic (it has no section comments) in the order
of `IlisMeta16.ili`. The translation of a model into another language, a basket of its own per
translated model.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    Collection,
    CoreObject,
    ElementRef,
    Topic,
    attribute,
    reference,
    structure,
)


@dataclass(kw_only=True)
class DocTextTranslation(CoreObject, kind=ClassKind.STRUCTURE, topic=Topic.MODEL_TRANSLATION):
    """
    The translation of a documentation of a meta element.

    Attributes:
        Text: The documentation in the language of the translation.
    """

    Text: str = attribute(mandatory=True)


@dataclass(kw_only=True)
class METranslation(CoreObject, kind=ClassKind.STRUCTURE, topic=Topic.MODEL_TRANSLATION):
    """
    The translation of a meta element.

    Attributes:
        Of: The meta element translated, in the basket of its model.
        TranslatedName: The name in the language of the translation.
        TranslatedDoc: The documentation in the language of the translation.
    """

    Of: ElementRef = reference(target="MetaElement", mandatory=True, external=True)
    TranslatedName: str | None = attribute()
    TranslatedDoc: list[DocTextTranslation] = structure(collection=Collection.LIST)


@dataclass(kw_only=True)
class Translation(CoreObject, kind=ClassKind.CLASS, topic=Topic.MODEL_TRANSLATION, oid=False):
    """
    The translation of a model into another language (NO OID). Its tid in the IMD is valid
    within the transfer only, ili2c writes `TRANSLATION.<translated model>`.

    Attributes:
        Language: The language of the translation (`LanguageCode`, TEXT*5).
        Translations: The translations of the meta elements of the model.
    """

    Language: str = attribute(mandatory=True)
    Translations: list[METranslation] = structure(collection=Collection.BAG)
