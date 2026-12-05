"""
The core: MODEL IlisMeta16 as `IlisMeta16.ili` defines it, the description of every INTERLIS
model, stateless. The conventions of the core classes (`metamodel`) and one package per topic
(`model_data`, `model_translation`). How an IMD encodes it is the business of
`formats.interlis.interlis_24.ilismeta16.imd`, which uses the core, never the other way round.
The metamodel versions and where logic belongs are told in `README.md` next to it.

The package above (`ImdTransfer`) is the binding of the old `Imd16Reader`, it goes with it.
"""
